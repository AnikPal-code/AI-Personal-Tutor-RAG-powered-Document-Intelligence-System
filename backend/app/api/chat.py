from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from app.services.ai_tutor_service import TutorProviderError, ai_available, generate_tutor_reply
from app.services.answer_service import build_answer, search_keywords, suggest_questions
from app.services.library_service import library

router = APIRouter()

NO_DOCUMENTS = "Upload a document to get started."
NO_MATCH = (
    "I couldn't find an answer to that in your notes. "
    "Try one of the suggested questions to explore something the document covers."
)


class ChatTurn(BaseModel):
    question: str = Field(max_length=2000)
    answer: str = Field(max_length=4000)


class ChatRequest(BaseModel):
    question: str = Field(max_length=2000)
    filename: str | None = None
    history: list[ChatTurn] = Field(default_factory=list, max_length=4)
    use_ai: bool = False


@router.get("/chat/capabilities")
def chat_capabilities():
    return {"ai_available": ai_available()}


@router.post("/chat")
def chat(request: ChatRequest):
    question = request.question.strip()
    if not question:
        raise HTTPException(status_code=422, detail="Enter a question before sending.")

    keywords = search_keywords(question, request.history)
    passages = library.search(keywords, request.filename, limit=8)
    if not passages and request.filename and library.document(request.filename) is None:
        raise HTTPException(status_code=404, detail="The selected document is no longer indexed.")

    evidence = passages or (library.search("", request.filename, limit=4) if keywords else [])
    reply = {"question": request.question, "mode": "local", "suggestions": [], "answer": NO_DOCUMENTS}
    if not evidence:
        return reply

    if request.use_ai and passages:
        if ai_available():
            try:
                ai_reply = generate_tutor_reply(question, passages=passages, history=request.history)
            except TutorProviderError:
                pass
            else:
                return {
                    "question": request.question,
                    "mode": "ai",
                    "answer": ai_reply.answer,
                    "suggestions": suggest_questions(
                        question, keywords, passages, request.history, preferred=ai_reply.suggestions,
                    ),
                }
        reply["ai_unavailable"] = True

    answer = build_answer(question, keywords, passages)
    reply["answer"] = answer or NO_MATCH
    reply["suggestions"] = suggest_questions(question, keywords if passages else "", evidence, request.history)
    return reply
