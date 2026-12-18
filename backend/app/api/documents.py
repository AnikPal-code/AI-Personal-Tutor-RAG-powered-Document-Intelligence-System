from fastapi import APIRouter

from app.services.library_service import library

router = APIRouter(tags=["Documents"])


@router.get("/documents")
def list_documents():
    return {"documents": library.documents()}
