from google import genai

from app.core.config import settings


class LLMService:
    def __init__(self):
        self.client = genai.Client(
            api_key=settings.GEMINI_API_KEY
        )

        self.model = "gemini-2.5-flash"

    def generate_answer(
        self,
        question: str,
        context: str
    ) -> str:

        prompt = f"""
You are an AI tutor.

Answer the question ONLY using the provided context.

If the answer is not present in the context, say:
"I couldn't find that information in the uploaded document."

Context:
{context}

Question:
{question}
"""

        response = self.client.models.generate_content(
            model=self.model,
            contents=prompt
        )

        if response.text is None:
            raise ValueError("ChatAI returned an empty response")

        return response.text