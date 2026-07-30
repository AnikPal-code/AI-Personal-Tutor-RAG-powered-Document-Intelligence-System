from chromadb import PersistentClient
from typing import cast
from app.core.config import settings


class VectorStoreService:
    def __init__(self):
        self.client = PersistentClient(
            path=settings.CHROMA_DB_PATH
        )

        self.collection = self.client.get_or_create_collection(
            name="documents"
        )

    def add_documents(
        self,
        chunks: list[str],
        embeddings: list[list[float]],
        filename: str
    ) -> None:

        ids = []
        metadatas = []

        for i in range(len(chunks)):
            ids.append(f"{filename}_{i}")

            metadatas.append({
                "filename": filename,
                "chunk": i
            })

        self.collection.add(
            ids=ids,
            documents=chunks,
            embeddings=cast(list, embeddings),
            metadatas=metadatas
        )

    def similarity_search(
        self,
        query_embedding: list[float],
        top_k: int = 5
    ):

        return self.collection.query(
            query_embeddings=[query_embedding],
            n_results=top_k
        )