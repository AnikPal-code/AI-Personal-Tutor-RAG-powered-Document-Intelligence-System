from google import genai

from app.core.config import settings


class EmbeddingService:
    def __init__(self):
        self.client = genai.Client(
            api_key=settings.GEMINI_API_KEY
        )

        self.model = "gemini-embedding-001"

    def embed_text(self, text: str) -> list[float]:
        response = self.client.models.embed_content(
            model=self.model,
            contents=text,
        )

        if not response.embeddings:
            raise ValueError("No embeddings returned.")

        values = response.embeddings[0].values

        if values is None:
            raise ValueError("Embedding values are missing.")

        return list(values)

    def embed_documents(self, chunks: list[str]) -> list[list[float]]:
        return [self.embed_text(chunk) for chunk in chunks]