from fastapi import APIRouter
from pydantic import BaseModel

from app.services.embedding_service import EmbeddingService
from app.services.vector_store_service import VectorStoreService
from app.services.llm_service import LLMService

router = APIRouter()


class ChatRequest(BaseModel):
    question: str


@router.post("/chat")
def chat(request: ChatRequest):

    # Step 1: Convert question into embedding
    embedding_service = EmbeddingService()
    query_embedding = embedding_service.embed_text(request.question)

    # Step 2: Search ChromaDB
    vector_store = VectorStoreService()
    results = vector_store.similarity_search(
        query_embedding=query_embedding,
        top_k=5
    )

    # Step 3: Build context from retrieved chunks
    documents = results["documents"][0]
    context = "\n\n".join(documents)

    # Step 4: Generate answer
    llm_service = LLMService()
    answer = llm_service.generate_answer(
        question=request.question,
        context=context
    )

    # Step 5: Return response
    return {
        "question": request.question,
        "answer": answer
    }