from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.api.upload import router as upload_router
from app.api.chat import router as chat_router
from app.api.documents import router as documents_router

app = FastAPI(
    title="AI Personal Tutor",
    version="1.0.0",
    description="Local document search and study tools"
)

# Permit the local frontend to read document previews on the API port.
app.add_middleware(
    CORSMiddleware,
    allow_origin_regex=r"https?://(?:localhost|127\.0\.0\.1|\[::1\])(?::[0-9]+)?",
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type"],
)

app.include_router(upload_router)
app.include_router(chat_router)
app.include_router(documents_router)


@app.get("/")
async def root():
    return {
        "status": "Running",
        "project": "AI Personal Tutor"
    }
