from pathlib import Path

from app.services.document_service import DocumentService
from app.services.chunking_service import ChunkingService

print("Starting...")

file_path = Path("uploads/AnikPal_Resume_ATS_Powered.pdf")   # Replace with your actual filename

print(file_path.exists())

text = DocumentService.extract_text(file_path)

print("Extracted text length:", len(text))

chunker = ChunkingService()

chunks = chunker.split_text(text)

print("Number of chunks:", len(chunks))

for i, chunk in enumerate(chunks[:3]):
    print(f"\nChunk {i+1}")
    print(chunk[:300])