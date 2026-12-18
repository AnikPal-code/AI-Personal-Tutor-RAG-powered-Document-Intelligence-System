class ChunkingService:
    SEPARATORS = ("\n\n", "\n", ". ", " ")

    def __init__(self, chunk_size: int = 1000, chunk_overlap: int = 200):
        if not 0 <= chunk_overlap < chunk_size:
            raise ValueError("Chunk overlap must be smaller than the chunk size.")
        self.chunk_size = chunk_size
        self.chunk_overlap = chunk_overlap

    def split_text(self, text: str) -> list[str]:
        text = text.strip()
        chunks = []
        start = 0
        while start < len(text):
            end = min(start + self.chunk_size, len(text))
            if end < len(text):
                earliest_break = start + max(self.chunk_size // 2, self.chunk_overlap + 1)
                for separator in self.SEPARATORS:
                    boundary = text.rfind(separator, earliest_break, end)
                    if boundary != -1:
                        end = boundary + len(separator)
                        break

            chunk = text[start:end].strip()
            if chunk:
                chunks.append(chunk)
            if end == len(text):
                break

            start = end - self.chunk_overlap
            # Start the overlap at a word boundary when one lies inside it.
            while start < end and not text[start - 1].isspace():
                start += 1
        return chunks
