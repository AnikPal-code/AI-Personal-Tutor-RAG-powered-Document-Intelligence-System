from fastapi import FastAPI
from app.api.upload import router as upload_router
from app.api.chat import router as chat_router

app = FastAPI(
    title="AI Personal Tutor",
    version="1.0.0",
    description="RAG-based AI Personal Tutor API"
)

app.include_router(upload_router)
app.include_router(chat_router)


@app.get("/")
async def root():
    return {
        "status": "Running",
        "project": "AI Personal Tutor"
    }