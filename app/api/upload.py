from pathlib import Path
import shutil

from fastapi import APIRouter, File, HTTPException, UploadFile
from app.services.vector_store_service import VectorStoreService
from app.core.config import settings
from app.services.document_service import DocumentService
from app.services.chunking_service import ChunkingService
from app.services.embedding_service import EmbeddingService

router = APIRouter(
    prefix="/upload",
    tags=["Upload"]
)

ALLOWED_EXTENSIONS = {".pdf", ".docx", ".txt"}


@router.post("/")
async def upload_file(file: UploadFile = File(...)):
    # Validate filename
    if not file.filename:
        raise HTTPException(
            status_code=400,
            detail="Filename is missing."
        )

    # Validate file extension
    extension = Path(file.filename).suffix.lower()

    if extension not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail="Only PDF, DOCX and TXT files are allowed."
        )

    # Create uploads directory
    upload_dir = Path(settings.UPLOAD_DIR)
    upload_dir.mkdir(parents=True, exist_ok=True)

    # Save uploaded file
    file_path = upload_dir / file.filename

    with open(file_path, "wb") as buffer:
        shutil.copyfileobj(file.file, buffer)

    # Extract text
    text = DocumentService.extract_text(file_path)

    # Split text into chunks
    chunker = ChunkingService()
    chunks = chunker.split_text(text)

    # Generate embedding for the first chunk (testing only)
    embedding_service = EmbeddingService()
    embeddings = embedding_service.embed_documents(chunks)
    
    vector_store = VectorStoreService()
    
    vector_store.add_documents(
        chunks=chunks,
        embeddings=embeddings,
        filename=file.filename
    )



    return {
        "message": "File uploaded successfully",
        "filename": file.filename,
        "characters": len(text),
        "chunks": len(chunks),
        "embedding_dimension": len(embeddings[0]),
        "stored_chunks": len(embeddings)
    }