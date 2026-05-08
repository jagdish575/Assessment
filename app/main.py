import base64
import hashlib
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

import httpx
from bson import ObjectId
from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from motor.motor_asyncio import AsyncIOMotorClient
from pymongo import ReturnDocument
from pymongo.errors import PyMongoError
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")

FRONTEND_DIR = BASE_DIR / "frontend"
STORAGE_DIR = Path(os.getenv("STORAGE_DIR", BASE_DIR / "storage"))
STORAGE_DIR.mkdir(parents=True, exist_ok=True)

MONGODB_URI = os.getenv("MONGODB_URI", "mongodb://localhost:27017")
DATABASE_NAME = os.getenv("DATABASE_NAME", "file_vault")

app = FastAPI(
    title="File Vault API",
    description="FastAPI implementation of the File Vault API with SHA-256 deduplication and MongoDB metadata storage.",
    version="1.0.0",
)

app.mount("/static", StaticFiles(directory=str(FRONTEND_DIR)), name="static")

client = AsyncIOMotorClient(MONGODB_URI)
db = client[DATABASE_NAME]
files_collection = db.files


def serialize_document(doc: dict) -> dict:
    return {
        "id": str(doc["_id"]),
        "name": doc["name"],
        "type": doc["type"],
        "size": doc["size"],
        "sha256": doc["sha256"],
        "occurrenceCount": doc["occurrenceCount"],
        "uploadDate": doc["uploadDate"].isoformat(),
    }


def compute_sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


async def fetch_remote_file(url: str) -> tuple[bytes, str, str]:
    async with httpx.AsyncClient(timeout=30.0, follow_redirects=True) as client:
        response = await client.get(url)
    if response.status_code != 200:
        raise HTTPException(status_code=400, detail=f"Unable to fetch URL: {url}")
    content_type = response.headers.get("content-type", "application/octet-stream")
    name = Path(url).name or "downloaded-file"
    return response.content, name, content_type


@app.get("/", response_class=FileResponse)
async def homepage():
    return FRONTEND_DIR / "index.html"


@app.get("/health")
async def health_check():
    try:
        await client.admin.command("ping")
    except PyMongoError as exc:
        raise HTTPException(status_code=503, detail=f"MongoDB connection failed: {exc}")
    return {"status": "ok", "database": DATABASE_NAME}


@app.post("/files")
async def upload_file(
    file: Optional[UploadFile] = File(None),
    base64_data: Optional[str] = Form(None),
    filename: Optional[str] = Form(None),
    content_type: Optional[str] = Form(None),
    file_url: Optional[str] = Form(None),
):
    if file_url:
        data, filename, content_type = await fetch_remote_file(file_url)
    elif file is not None:
        data = await file.read()
        filename = filename or file.filename
        content_type = content_type or file.content_type or "application/octet-stream"
    elif base64_data is not None:
        try:
            data = base64.b64decode(base64_data)
        except Exception:
            raise HTTPException(status_code=400, detail="Invalid base64 data")
        if not filename:
            raise HTTPException(status_code=400, detail="filename is required when sending base64 data")
        content_type = content_type or "application/octet-stream"
    else:
        raise HTTPException(status_code=400, detail="Provide a file, a file_url, or base64_data")

    if not filename:
        raise HTTPException(status_code=400, detail="The file name cannot be empty")
    if len(data) == 0:
        raise HTTPException(status_code=400, detail="Uploaded data is empty")

    sha256 = compute_sha256(data)
    try:
        existing = await files_collection.find_one({"sha256": sha256})
        if existing:
            updated = await files_collection.find_one_and_update(
                {"sha256": sha256},
                {"$inc": {"occurrenceCount": 1}},
                return_document=ReturnDocument.AFTER,
            )
            return JSONResponse(content=serialize_document(updated))

        storage_path = STORAGE_DIR / sha256
        storage_path.write_bytes(data)

        metadata = {
            "name": filename,
            "type": content_type,
            "size": len(data),
            "sha256": sha256,
            "occurrenceCount": 1,
            "uploadDate": datetime.now(timezone.utc),
            "storagePath": str(storage_path),
        }
        result = await files_collection.insert_one(metadata)
    except PyMongoError as exc:
        raise HTTPException(status_code=503, detail=f"MongoDB operation failed: {exc}")

    metadata["_id"] = result.inserted_id
    return JSONResponse(content=serialize_document(metadata), status_code=201)


@app.get("/files")
async def list_files():
    documents = []
    try:
        async for doc in files_collection.find():
            documents.append(serialize_document(doc))
    except PyMongoError as exc:
        raise HTTPException(status_code=503, detail=f"MongoDB operation failed: {exc}")
    total_occupied_size = sum(item["size"] for item in documents)
    return {"files": documents, "totalOccupiedSize": total_occupied_size}


@app.delete("/files/{file_id}")
async def delete_file(file_id: str):
    try:
        oid = ObjectId(file_id)
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid file ID")

    try:
        document = await files_collection.find_one({"_id": oid})
    except PyMongoError as exc:
        raise HTTPException(status_code=503, detail=f"MongoDB operation failed: {exc}")
    if document is None:
        raise HTTPException(status_code=404, detail="File metadata not found")

    if document["occurrenceCount"] > 1:
        try:
            updated = await files_collection.find_one_and_update(
                {"_id": oid},
                {"$inc": {"occurrenceCount": -1}},
                return_document=ReturnDocument.AFTER,
            )
        except PyMongoError as exc:
            raise HTTPException(status_code=503, detail=f"MongoDB operation failed: {exc}")
        return serialize_document(updated)

    storage_path = Path(document["storagePath"])
    if storage_path.exists():
        storage_path.unlink()

    try:
        await files_collection.delete_one({"_id": oid})
    except PyMongoError as exc:
        raise HTTPException(status_code=503, detail=f"MongoDB operation failed: {exc}")
    return {"deleted": True, "id": file_id}
