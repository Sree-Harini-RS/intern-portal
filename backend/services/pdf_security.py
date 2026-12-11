import os
import uuid
from fastapi import UploadFile, HTTPException

UPLOAD_DIR = "uploads"
MAX_FILE_SIZE = 5 * 1024 * 1024  # 5 MB
DANGEROUS_TAGS = [b"/JavaScript", b"/JS", b"/OpenAction", b"/Launch"]

os.makedirs(UPLOAD_DIR, exist_ok=True)

async def validate_and_save_pdf(file: UploadFile) -> tuple[str, str]:
    content = await file.read()

    if len(content) == 0 or len(content) > MAX_FILE_SIZE:
        raise HTTPException(status_code=400, detail="File must be a PDF under 5 MB.")

    if not content.startswith(b"%PDF-"):
        raise HTTPException(status_code=400, detail="Invalid file format. Only genuine PDFs are allowed.")

    for tag in DANGEROUS_TAGS:
        if tag in content:
            raise HTTPException(status_code=400, detail="PDF rejected: contains embedded scripts or unsafe actions.")

    safe_filename = f"{uuid.uuid4().hex}.pdf"
    file_path = os.path.join(UPLOAD_DIR, safe_filename)

    with open(file_path, "wb") as f:
        f.write(content)

    return safe_filename, file_path