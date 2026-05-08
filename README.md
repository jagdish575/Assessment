# File Vault API

A FastAPI-based file vault implementation with a simple HTML/CSS/JavaScript frontend. This project follows the assessment requirements from the Word document:

- MongoDB for metadata storage, matching the suggested MongoDB Atlas design.
- SHA-256 duplicate detection.
- `occurrenceCount` tracking for uploaded files.
- Local filesystem storage for file blobs.
- `totalOccupiedSize` computed as the sum of unique file sizes.

## Why MongoDB?

The assessment document recommended MongoDB Atlas for metadata. MongoDB is a good fit here because:

- It stores file metadata flexibly and scalably.
- It supports a schema for metadata fields like `name`, `size`, `type`, `sha256`, `occurrenceCount`, and `uploadDate`.
- It simplifies deduplication and occurrence counting with atomic update operations.

## Project Structure

- `app/main.py` — FastAPI application logic and endpoints.
- `frontend/index.html` — Frontend UI for uploading files and listing vault contents.
- `frontend/styles.css` — CSS styling.
- `frontend/script.js` — JavaScript client for API communication.
- `storage/` — Generated at runtime for physical file storage.

## Setup

1. Create a Python virtual environment:

```bash
python -m venv .venv
.\.venv\Scripts\activate
```

2. Install dependencies:

```bash
pip install -r requirements.txt
```

3. Configure your database URI in an `.env` file or environment variable:

```ini
MONGODB_URI=mongodb://localhost:27017
DATABASE_NAME=file_vault
STORAGE_DIR=storage
```

For MongoDB Atlas, use the Atlas connection string in `MONGODB_URI`.

4. Run the application:

```bash
uvicorn app.main:app --reload
```

5. Open the frontend at `http://127.0.0.1:8000`.

## API Endpoints

- `POST /files` — Upload a file by form upload, URL, or base64 payload.
- `GET /files` — List stored files and return `totalOccupiedSize`.
- `DELETE /files/{id}` — Delete by ID, decrementing `occurrenceCount` or removing the file when necessary.

## Sample curl Requests

Replace `BASE_URL` with your Render URL after deployment, for example `https://your-app.onrender.com`.

Upload a local file:

```bash
curl -X POST "$BASE_URL/files" \
  -F "file=@./file-a.txt"
```

Upload by URL:

```bash
curl -X POST "$BASE_URL/files" \
  -F "file_url=https://example.com/file.pdf"
```

Upload base64 content:

```bash
curl -X POST "$BASE_URL/files" \
  -F "base64_data=SGVsbG8gRmlsZSBWYXVsdA==" \
  -F "filename=hello.txt" \
  -F "content_type=text/plain"
```

List files:

```bash
curl "$BASE_URL/files"
```

Delete a file:

```bash
curl -X DELETE "$BASE_URL/files/<file_id>"
```

## Notes

- Duplicate uploads with the same SHA-256 do not increase storage size.
- Deleting a file decrements `occurrenceCount` and only removes the physical file once the count reaches zero.
