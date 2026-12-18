from pathlib import Path

from docx import Document as DocxDocument
from pypdf import PdfReader


class DocumentService:

    @staticmethod
    def extract_text(file_path: Path) -> str:
        extension = file_path.suffix.lower()

        if extension == ".pdf":
            return DocumentService._read_pdf(file_path)

        elif extension == ".docx":
            return DocumentService._read_docx(file_path)

        elif extension == ".txt":
            return DocumentService._read_txt(file_path)

        raise ValueError(f"Unsupported file type: {extension}")

    @staticmethod
    def _read_pdf(file_path: Path) -> str:
        reader = PdfReader(str(file_path))

        pages = []

        for page in reader.pages:
            extracted = page.extract_text()
            if extracted:
                pages.append(extracted + "\n")

        return "".join(pages)

    @staticmethod
    def _read_docx(file_path: Path) -> str:
        doc = DocxDocument(str(file_path))

        return "\n".join(
            paragraph.text
            for paragraph in doc.paragraphs
        )

    @staticmethod
    def _read_txt(file_path: Path) -> str:
        return file_path.read_text(
            encoding="utf-8",
            errors="ignore"
        )
