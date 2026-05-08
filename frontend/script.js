const uploadForm = document.getElementById('upload-form');
const fileInput = document.getElementById('file-input');
const fileUrlInput = document.getElementById('file-url');
const uploadMessage = document.getElementById('upload-message');
const filesTable = document.getElementById('files-table');
const totalSizeLabel = document.getElementById('total-size');

const formatBytes = (bytes) => {
  if (bytes === 0) return '0 bytes';
  const k = 1024;
  const sizes = ['bytes', 'KB', 'MB', 'GB', 'TB'];
  const i = Math.floor(Math.log(bytes) / Math.log(k));
  return `${parseFloat((bytes / k ** i).toFixed(2))} ${sizes[i]}`;
};

const fetchFiles = async () => {
  const response = await fetch('/files');
  const data = await response.json();
  renderFiles(data.files, data.totalOccupiedSize);
};

const renderFiles = (files, totalOccupiedSize) => {
  totalSizeLabel.textContent = `Total occupied size: ${formatBytes(totalOccupiedSize)}`;
  filesTable.innerHTML = '';

  if (files.length === 0) {
    filesTable.innerHTML = '<tr><td colspan="6">No files uploaded yet.</td></tr>';
    return;
  }

  files.forEach((file) => {
    const row = document.createElement('tr');
    row.innerHTML = `
      <td>${file.name}</td>
      <td>${file.type}</td>
      <td>${formatBytes(file.size)}</td>
      <td>${file.occurrenceCount}</td>
      <td>${new Date(file.uploadDate).toLocaleString()}</td>
      <td><button data-id="${file.id}">Delete</button></td>
    `;
    row.querySelector('button').addEventListener('click', () => deleteFile(file.id));
    filesTable.appendChild(row);
  });
};

const deleteFile = async (fileId) => {
  const response = await fetch(`/files/${fileId}`, { method: 'DELETE' });
  if (!response.ok) {
    uploadMessage.textContent = 'Unable to delete file.';
    return;
  }
  uploadMessage.textContent = 'File deletion updated.';
  fetchFiles();
};

uploadForm.addEventListener('submit', async (event) => {
  event.preventDefault();
  uploadMessage.textContent = 'Uploading...';

  const formData = new FormData();
  if (fileInput.files.length > 0) {
    formData.append('file', fileInput.files[0]);
  } else if (fileUrlInput.value.trim()) {
    formData.append('file_url', fileUrlInput.value.trim());
  } else {
    uploadMessage.textContent = 'Please select a file or provide a file URL.';
    return;
  }

  const response = await fetch('/files', {
    method: 'POST',
    body: formData,
  });

  if (!response.ok) {
    const body = await response.json();
    uploadMessage.textContent = body.detail || 'Upload failed';
    return;
  }

  const data = await response.json();
  uploadMessage.textContent = `Uploaded ${data.name}. occurrenceCount=${data.occurrenceCount}`;
  fileInput.value = '';
  fileUrlInput.value = '';
  fetchFiles();
});

fetchFiles();
