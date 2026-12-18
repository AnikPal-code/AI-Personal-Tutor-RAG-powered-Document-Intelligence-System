from pathlib import Path, PureWindowsPath
from tempfile import TemporaryDirectory

from anyio import CapacityLimiter, to_thread
from fastapi import APIRouter, File, HTTPException, UploadFile

from app.services.library_service import (
    ALLOWED_EXTENSIONS,
    UnreadableDocumentError,
    copy_with_digest,
    library,
)

router = APIRouter(prefix="/upload", tags=["Upload"])

MAX_UPLOAD_BYTES = 50 * 1024 * 1024
upload_limiter = CapacityLimiter(1)


@router.post("/")
async def upload_file(file: UploadFile = File(...)):
    filename = file.filename
    if not filename:
        raise HTTPException(status_code=400, detail="Filename is missing.")
    windows_name = PureWindowsPath(filename)
    if (
        Path(filename).name != filename
        or windows_name.name != filename
        or windows_name.is_reserved()
        or any(char in '<>:"/\\|?*' or ord(char) < 32 for char in filename)
    ):
        raise HTTPException(status_code=400, detail="Use a valid filename without a directory.")
    if Path(filename).suffix.lower() not in ALLOWED_EXTENSIONS:
        raise HTTPException(status_code=400, detail="Only PDF, DOCX and TXT files are allowed.")
    if file.size is not None and file.size > MAX_UPLOAD_BYTES:
        raise HTTPException(status_code=413, detail="Files must be 50 MB or smaller.")

    return await to_thread.run_sync(process_upload, file, filename, limiter=upload_limiter)


def process_upload(file: UploadFile, filename: str):
    try:
        library.uploads.mkdir(parents=True, exist_ok=True)
        with TemporaryDirectory(dir=library.uploads) as workdir:
            staged_path = Path(workdir) / filename
            with staged_path.open("wb") as target:
                digest = copy_with_digest(file.file, target)
                size = target.tell()
            result = library.index_upload(staged_path, size, digest)
    except UnreadableDocumentError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except PermissionError as exc:
        raise HTTPException(status_code=503, detail="The server could not write to the uploads folder.") from exc

    document = result.document
    messages = {
        "indexed": "Document indexed successfully.",
        "updated": "Document updated successfully.",
        "unchanged": "This version is already indexed.",
    }
    return {
        "message": messages[result.status],
        "filename": document.filename,
        "characters": result.characters,
        "chunks": document.chunks,
        "stored_chunks": document.chunks,
        "document": document,
        "status": result.status,
    }
