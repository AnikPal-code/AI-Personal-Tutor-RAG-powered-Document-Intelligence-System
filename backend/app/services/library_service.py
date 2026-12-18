from __future__ import annotations

from contextlib import closing, contextmanager
from dataclasses import dataclass
from datetime import datetime, timezone
from functools import cache
from hashlib import sha256
from itertools import groupby
import logging
import os
from pathlib import Path
import re
import shutil
import sqlite3
from threading import Lock
from typing import BinaryIO
from zipfile import BadZipFile

from docx.opc.exceptions import PackageNotFoundError
from lxml.etree import XMLSyntaxError
from pypdf.errors import PdfReadError

from app.core.config import settings
from app.services.chunking_service import ChunkingService
from app.services.document_service import DocumentService

ALLOWED_EXTENSIONS = {".pdf", ".docx", ".txt"}
PREVIEW_LENGTH = 900
SEARCH_STOP_WORDS = frozenset(
    "a about an and are as at be by can could define did do does for from had has have how i "
    "in is it its me of on or please should tell than that the their them these they this those "
    "to use was were what when where which who why will with would you your".split()
)
logger = logging.getLogger(__name__)

SCHEMA = """
CREATE TABLE IF NOT EXISTS documents (
    document_key TEXT PRIMARY KEY,
    filename TEXT NOT NULL,
    size INTEGER,
    chunks INTEGER NOT NULL,
    characters INTEGER NOT NULL,
    digest TEXT,
    updated_at TEXT NOT NULL,
    preview TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS passages (
    id INTEGER PRIMARY KEY,
    document_key TEXT NOT NULL REFERENCES documents(document_key),
    position INTEGER NOT NULL,
    body TEXT NOT NULL,
    UNIQUE(document_key, position)
);
CREATE VIRTUAL TABLE IF NOT EXISTS passage_search USING fts5(
    body, content='passages', content_rowid='id',
    tokenize='porter unicode61 remove_diacritics 2'
);
CREATE TRIGGER IF NOT EXISTS insert_passage AFTER INSERT ON passages BEGIN
    INSERT INTO passage_search(rowid, body) VALUES (new.id, new.body);
END;
CREATE TRIGGER IF NOT EXISTS delete_passage AFTER DELETE ON passages BEGIN
    INSERT INTO passage_search(passage_search, rowid, body)
    VALUES ('delete', old.id, old.body);
END;
"""


@dataclass(frozen=True)
class Document:
    filename: str
    size: int | None
    chunks: int
    updated_at: str
    preview: str


@dataclass(frozen=True)
class Passage:
    filename: str
    text: str


@dataclass(frozen=True)
class IndexedUpload:
    document: Document
    status: str
    characters: int


class UnreadableDocumentError(ValueError):
    pass


def copy_with_digest(source: BinaryIO, target: BinaryIO) -> str:
    digest = sha256()
    while block := source.read(1024 * 1024):
        digest.update(block)
        target.write(block)
    return digest.hexdigest()


@cache
def get_chunker() -> ChunkingService:
    return ChunkingService()


def read_document(path: Path) -> tuple[str, list[str]]:
    try:
        text = DocumentService.extract_text(path)
    except (BadZipFile, KeyError, OSError, PackageNotFoundError, PdfReadError, ValueError, XMLSyntaxError) as exc:
        raise UnreadableDocumentError("The file could not be read.") from exc

    chunks = get_chunker().split_text(text)
    if not chunks:
        raise UnreadableDocumentError("No readable text was found in this file.")
    return text, chunks


def to_document(row: sqlite3.Row) -> Document:
    return Document(row["filename"], row["size"], row["chunks"], row["updated_at"], row["preview"])


class DocumentLibrary:
    def __init__(self, database: Path, uploads: Path, legacy_database: Path):
        self.database = database
        self.uploads = uploads
        self.legacy_database = legacy_database
        self._initialize_lock = Lock()
        self._initialized = False

    @contextmanager
    def _connection(self):
        with closing(sqlite3.connect(self.database, timeout=30)) as db:
            db.row_factory = sqlite3.Row
            db.execute("PRAGMA foreign_keys = ON")
            with db:
                yield db

    def _initialize(self) -> None:
        if self._initialized:
            return
        with self._initialize_lock:
            if self._initialized:
                return
            self.database.parent.mkdir(parents=True, exist_ok=True)
            with self._connection() as db:
                db.executescript(SCHEMA)
                db.execute("BEGIN IMMEDIATE")
                if not db.execute("PRAGMA user_version").fetchone()[0]:
                    self._import_original_uploads(db)
                    self._import_legacy_chunks(db)
                    db.execute("PRAGMA user_version = 1")
            self._initialized = True

    def _import_original_uploads(self, db: sqlite3.Connection) -> None:
        if not self.uploads.is_dir():
            return
        for path in sorted(self.uploads.iterdir()):
            if path.is_symlink() or not path.is_file() or path.suffix.lower() not in ALLOWED_EXTENSIONS:
                continue
            try:
                text, chunks = read_document(path)
                with path.open("rb") as source:
                    digest = sha256()
                    while block := source.read(1024 * 1024):
                        digest.update(block)
                stat = path.stat()
            except (OSError, UnreadableDocumentError):
                logger.warning("An original upload could not be imported.")
                continue
            updated_at = datetime.fromtimestamp(stat.st_mtime, timezone.utc).isoformat()
            self._write_document(db, path.name, stat.st_size, digest.hexdigest(), updated_at, text, chunks)

    def _import_legacy_chunks(self, db: sqlite3.Connection) -> None:
        if not self.legacy_database.is_file():
            return
        uri = f"{self.legacy_database.resolve().as_uri()}?mode=ro"
        updated_at = datetime.fromtimestamp(self.legacy_database.stat().st_mtime, timezone.utc).isoformat()
        # Read the text and filename metadata from the previous Chroma schema.
        # Its vectors and original files are left in place.
        try:
            with closing(sqlite3.connect(uri, uri=True)) as legacy:
                rows = legacy.execute("""
                    SELECT filename.string_value, passage.string_value
                    FROM collections AS library
                    JOIN segments AS segment ON segment.collection = library.id
                    JOIN embeddings AS embedding ON embedding.segment_id = segment.id
                    JOIN embedding_metadata AS filename
                        ON filename.id = embedding.id AND filename.key = 'filename'
                    JOIN embedding_metadata AS passage
                        ON passage.id = embedding.id AND passage.key = 'chroma:document'
                    LEFT JOIN embedding_metadata AS ordinal
                        ON ordinal.id = embedding.id AND ordinal.key = 'chunk'
                    WHERE library.name = 'documents'
                        AND filename.string_value IS NOT NULL AND passage.string_value IS NOT NULL
                    ORDER BY filename.string_value, ordinal.int_value, embedding.id
                """)
                for filename, items in groupby(rows, key=lambda row: row[0]):
                    if self._find(db, filename) is not None:
                        continue
                    chunks = [row[1] for row in items if row[1].strip()]
                    if chunks:
                        self._write_document(db, filename, None, None, updated_at, "\n\n".join(chunks), chunks)
        except sqlite3.OperationalError as exc:
            if "no such table" not in str(exc) and "no such column" not in str(exc):
                raise
            logger.warning("The legacy Chroma index did not use a supported schema.")

    def documents(self) -> list[Document]:
        self._initialize()
        with self._connection() as db:
            rows = db.execute("SELECT * FROM documents ORDER BY updated_at DESC, filename COLLATE NOCASE")
            return [to_document(row) for row in rows]

    def document(self, filename: str) -> Document | None:
        self._initialize()
        with self._connection() as db:
            row = self._find(db, filename)
            return to_document(row) if row else None

    @staticmethod
    def _find(db: sqlite3.Connection, filename: str) -> sqlite3.Row | None:
        return db.execute(
            "SELECT * FROM documents WHERE document_key = ?", (os.path.normcase(filename),)
        ).fetchone()

    @staticmethod
    def _write_document(
        db: sqlite3.Connection,
        filename: str,
        size: int | None,
        digest: str | None,
        updated_at: str,
        text: str,
        chunks: list[str],
    ) -> Document:
        key = os.path.normcase(filename)
        excerpt = text.strip()
        preview = excerpt[:PREVIEW_LENGTH].rstrip() + "…" if len(excerpt) > PREVIEW_LENGTH else excerpt
        db.execute("""
            INSERT INTO documents (document_key, filename, size, chunks, characters, digest, updated_at, preview)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT (document_key) DO UPDATE SET
                filename = excluded.filename, size = excluded.size, chunks = excluded.chunks,
                characters = excluded.characters, digest = excluded.digest,
                updated_at = excluded.updated_at, preview = excluded.preview
        """, (key, filename, size, len(chunks), len(text), digest, updated_at, preview))
        db.execute("DELETE FROM passages WHERE document_key = ?", (key,))
        db.executemany(
            "INSERT INTO passages (document_key, position, body) VALUES (?, ?, ?)",
            ((key, position, chunk) for position, chunk in enumerate(chunks)),
        )
        return Document(filename, size, len(chunks), updated_at, preview)

    def index_upload(self, staged_path: Path, size: int, digest: str) -> IndexedUpload:
        self._initialize()
        filename = staged_path.name
        with self._connection() as db:
            previous = self._find(db, filename)
            if previous and previous["digest"] == digest:
                return IndexedUpload(to_document(previous), "unchanged", previous["characters"])

        text, chunks = read_document(staged_path)
        destination = self.uploads / filename
        with self._connection() as db:
            db.execute("BEGIN IMMEDIATE")
            previous = self._find(db, filename)
            if previous and previous["digest"] == digest:
                return IndexedUpload(to_document(previous), "unchanged", previous["characters"])
            updated_at = datetime.now(timezone.utc).isoformat()
            document = self._write_document(db, filename, size, digest, updated_at, text, chunks)

            # Keep the prior original available if the index commit fails after the swap.
            backup = staged_path.parent / "previous.original"
            if destination.exists():
                try:
                    os.link(destination, backup)
                except OSError:
                    shutil.copy2(destination, backup)
            try:
                staged_path.replace(destination)
                try:
                    db.commit()
                except sqlite3.Error:
                    if backup.exists():
                        backup.replace(destination)
                    else:
                        destination.unlink()
                    raise
            except PermissionError as exc:
                raise UnreadableDocumentError("The server could not save this file. Close it elsewhere and try again.") from exc
        return IndexedUpload(document, "updated" if previous else "indexed", len(text))

    def search(self, question: str, filename: str | None = None, limit: int = 6) -> list[Passage]:
        self._initialize()
        key = os.path.normcase(filename) if filename else None
        params = {"key": key, "limit": limit}
        if not question.strip():
            sql = """
                SELECT d.filename, p.body
                FROM passages AS p JOIN documents AS d ON d.document_key = p.document_key
                WHERE (:key IS NULL OR p.document_key = :key)
                ORDER BY d.updated_at DESC, d.filename, p.position
                LIMIT :limit
            """
        else:
            terms = list(dict.fromkeys(re.findall(r"[^\W_]+", question.casefold())))
            words = [word for word in terms if word not in SEARCH_STOP_WORDS and (len(word) > 1 or word.isdigit())]
            if not words:
                return []
            params["query"] = " OR ".join(f'"{word}"' for word in words[:32])
            sql = """
                SELECT d.filename, p.body
                FROM passage_search
                JOIN passages AS p ON p.id = passage_search.rowid
                JOIN documents AS d ON d.document_key = p.document_key
                WHERE passage_search MATCH :query AND (:key IS NULL OR p.document_key = :key)
                ORDER BY bm25(passage_search), d.updated_at DESC, p.position
                LIMIT :limit
            """
        with self._connection() as db:
            return [Passage(row["filename"], row["body"]) for row in db.execute(sql, params)]


library = DocumentLibrary(
    Path(settings.LIBRARY_DB_PATH),
    Path(settings.UPLOAD_DIR),
    Path(settings.CHROMA_DB_PATH) / "chroma.sqlite3",
)
