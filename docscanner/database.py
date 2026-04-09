"""SQLite database layer — schema, CRUD operations, and full-text search."""

import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import List, Optional

from .models import BackupRecord, Document, DriveSyncRecord

SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS documents (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    filename        TEXT NOT NULL,
    original_path   TEXT NOT NULL,
    stored_path     TEXT NOT NULL,
    category        TEXT NOT NULL DEFAULT 'other',
    ocr_text        TEXT,
    date_scanned    TEXT NOT NULL,
    checksum_sha256 TEXT NOT NULL,
    file_size_bytes INTEGER NOT NULL,
    page_count      INTEGER DEFAULT 1,
    tags            TEXT DEFAULT '',
    notes           TEXT DEFAULT '',
    created_at      TEXT NOT NULL DEFAULT (datetime('now')),
    updated_at      TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS drive_sync (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    document_id     INTEGER NOT NULL UNIQUE REFERENCES documents(id) ON DELETE CASCADE,
    drive_file_id   TEXT,
    drive_folder_id TEXT,
    drive_checksum  TEXT,
    upload_status   TEXT NOT NULL DEFAULT 'pending',
    uploaded_at     TEXT,
    verified_at     TEXT,
    last_error      TEXT
);

CREATE TABLE IF NOT EXISTS backups (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    document_id     INTEGER NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
    backup_type     TEXT NOT NULL,
    backup_path     TEXT NOT NULL,
    checksum_sha256 TEXT NOT NULL,
    encrypted       INTEGER NOT NULL DEFAULT 1,
    created_at      TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE INDEX IF NOT EXISTS idx_documents_category ON documents(category);
CREATE INDEX IF NOT EXISTS idx_documents_date_scanned ON documents(date_scanned);
CREATE INDEX IF NOT EXISTS idx_drive_sync_status ON drive_sync(upload_status);
CREATE INDEX IF NOT EXISTS idx_backups_document_id ON backups(document_id);

CREATE VIRTUAL TABLE IF NOT EXISTS documents_fts USING fts5(
    ocr_text,
    content='documents',
    content_rowid='id'
);

CREATE TRIGGER IF NOT EXISTS documents_fts_ai AFTER INSERT ON documents BEGIN
    INSERT INTO documents_fts(rowid, ocr_text) VALUES (new.id, new.ocr_text);
END;

CREATE TRIGGER IF NOT EXISTS documents_fts_ad AFTER DELETE ON documents BEGIN
    INSERT INTO documents_fts(documents_fts, rowid, ocr_text) VALUES('delete', old.id, old.ocr_text);
END;

CREATE TRIGGER IF NOT EXISTS documents_fts_au AFTER UPDATE OF ocr_text ON documents BEGIN
    INSERT INTO documents_fts(documents_fts, rowid, ocr_text) VALUES('delete', old.id, old.ocr_text);
    INSERT INTO documents_fts(rowid, ocr_text) VALUES (new.id, new.ocr_text);
END;
"""


class Database:
    def __init__(self, db_path: str):
        self.db_path = db_path
        Path(db_path).parent.mkdir(parents=True, exist_ok=True)
        self._init_schema()

    def _init_schema(self):
        with self._connect() as conn:
            conn.executescript(SCHEMA_SQL)

    @contextmanager
    def _connect(self):
        conn = sqlite3.connect(self.db_path)
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute("PRAGMA foreign_keys=ON")
        conn.row_factory = sqlite3.Row
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    # --- Document CRUD ---

    def insert_document(self, doc: Document) -> int:
        now = datetime.now(timezone.utc).isoformat()
        with self._connect() as conn:
            cursor = conn.execute(
                """INSERT INTO documents
                   (filename, original_path, stored_path, category, ocr_text,
                    date_scanned, checksum_sha256, file_size_bytes, page_count,
                    tags, notes, created_at, updated_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    doc.filename, doc.original_path, doc.stored_path,
                    doc.category, doc.ocr_text, doc.date_scanned,
                    doc.checksum_sha256, doc.file_size_bytes, doc.page_count,
                    doc.tags, doc.notes, now, now,
                ),
            )
            doc_id = cursor.lastrowid
            # Create initial drive_sync record
            conn.execute(
                "INSERT INTO drive_sync (document_id) VALUES (?)",
                (doc_id,),
            )
            return doc_id

    def get_document(self, doc_id: int) -> Optional[Document]:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM documents WHERE id = ?", (doc_id,)
            ).fetchone()
            if row:
                return self._row_to_document(row)
            return None

    def list_documents(
        self,
        category: Optional[str] = None,
        limit: int = 100,
        offset: int = 0,
    ) -> List[Document]:
        with self._connect() as conn:
            if category:
                rows = conn.execute(
                    "SELECT * FROM documents WHERE category = ? ORDER BY date_scanned DESC LIMIT ? OFFSET ?",
                    (category, limit, offset),
                ).fetchall()
            else:
                rows = conn.execute(
                    "SELECT * FROM documents ORDER BY date_scanned DESC LIMIT ? OFFSET ?",
                    (limit, offset),
                ).fetchall()
            return [self._row_to_document(r) for r in rows]

    def count_documents(self, category: Optional[str] = None) -> int:
        with self._connect() as conn:
            if category:
                row = conn.execute(
                    "SELECT COUNT(*) as cnt FROM documents WHERE category = ?",
                    (category,),
                ).fetchone()
            else:
                row = conn.execute("SELECT COUNT(*) as cnt FROM documents").fetchone()
            return row["cnt"]

    def update_document_category(self, doc_id: int, category: str):
        now = datetime.now(timezone.utc).isoformat()
        with self._connect() as conn:
            conn.execute(
                "UPDATE documents SET category = ?, updated_at = ? WHERE id = ?",
                (category, now, doc_id),
            )

    def delete_document(self, doc_id: int):
        with self._connect() as conn:
            conn.execute("DELETE FROM documents WHERE id = ?", (doc_id,))

    def search_documents(self, query: str, limit: int = 50) -> List[Document]:
        # Wrap each token in quotes to handle special chars like hyphens
        safe_query = " ".join(f'"{token}"' for token in query.split())
        with self._connect() as conn:
            rows = conn.execute(
                """SELECT d.* FROM documents d
                   JOIN documents_fts fts ON d.id = fts.rowid
                   WHERE documents_fts MATCH ?
                   ORDER BY rank LIMIT ?""",
                (safe_query, limit),
            ).fetchall()
            return [self._row_to_document(r) for r in rows]

    # --- Drive Sync ---

    def get_drive_sync(self, document_id: int) -> Optional[DriveSyncRecord]:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM drive_sync WHERE document_id = ?", (document_id,)
            ).fetchone()
            if row:
                return DriveSyncRecord(
                    id=row["id"],
                    document_id=row["document_id"],
                    drive_file_id=row["drive_file_id"],
                    drive_folder_id=row["drive_folder_id"],
                    drive_checksum=row["drive_checksum"],
                    upload_status=row["upload_status"],
                    uploaded_at=row["uploaded_at"],
                    verified_at=row["verified_at"],
                    last_error=row["last_error"],
                )
            return None

    def update_drive_sync(
        self,
        document_id: int,
        drive_file_id: str,
        drive_folder_id: str,
        drive_checksum: Optional[str] = None,
        status: str = "uploaded",
    ):
        now = datetime.now(timezone.utc).isoformat()
        with self._connect() as conn:
            conn.execute(
                """UPDATE drive_sync
                   SET drive_file_id = ?, drive_folder_id = ?,
                       drive_checksum = ?, upload_status = ?,
                       uploaded_at = ?, last_error = NULL
                   WHERE document_id = ?""",
                (drive_file_id, drive_folder_id, drive_checksum, status, now, document_id),
            )

    def set_drive_error(self, document_id: int, error: str):
        with self._connect() as conn:
            conn.execute(
                "UPDATE drive_sync SET upload_status = 'failed', last_error = ? WHERE document_id = ?",
                (error, document_id),
            )

    def get_pending_uploads(self) -> List[Document]:
        with self._connect() as conn:
            rows = conn.execute(
                """SELECT d.* FROM documents d
                   JOIN drive_sync ds ON d.id = ds.document_id
                   WHERE ds.upload_status IN ('pending', 'failed')
                   ORDER BY d.date_scanned""",
            ).fetchall()
            return [self._row_to_document(r) for r in rows]

    # --- Backup ---

    def insert_backup(self, record: BackupRecord) -> int:
        with self._connect() as conn:
            cursor = conn.execute(
                """INSERT INTO backups
                   (document_id, backup_type, backup_path, checksum_sha256, encrypted)
                   VALUES (?, ?, ?, ?, ?)""",
                (
                    record.document_id, record.backup_type, record.backup_path,
                    record.checksum_sha256, int(record.encrypted),
                ),
            )
            return cursor.lastrowid

    def get_backups_for_document(self, document_id: int) -> List[BackupRecord]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM backups WHERE document_id = ? ORDER BY created_at DESC",
                (document_id,),
            ).fetchall()
            return [
                BackupRecord(
                    id=r["id"],
                    document_id=r["document_id"],
                    backup_type=r["backup_type"],
                    backup_path=r["backup_path"],
                    checksum_sha256=r["checksum_sha256"],
                    encrypted=bool(r["encrypted"]),
                    created_at=r["created_at"],
                )
                for r in rows
            ]

    # --- Stats ---

    def get_stats(self) -> dict:
        with self._connect() as conn:
            total = conn.execute("SELECT COUNT(*) as cnt FROM documents").fetchone()["cnt"]
            by_category = conn.execute(
                "SELECT category, COUNT(*) as cnt FROM documents GROUP BY category ORDER BY cnt DESC"
            ).fetchall()
            total_size = conn.execute(
                "SELECT COALESCE(SUM(file_size_bytes), 0) as total FROM documents"
            ).fetchone()["total"]
            synced = conn.execute(
                "SELECT COUNT(*) as cnt FROM drive_sync WHERE upload_status = 'uploaded' OR upload_status = 'verified'"
            ).fetchone()["cnt"]
            pending = conn.execute(
                "SELECT COUNT(*) as cnt FROM drive_sync WHERE upload_status = 'pending'"
            ).fetchone()["cnt"]
            failed = conn.execute(
                "SELECT COUNT(*) as cnt FROM drive_sync WHERE upload_status = 'failed'"
            ).fetchone()["cnt"]
            return {
                "total_documents": total,
                "by_category": {r["category"]: r["cnt"] for r in by_category},
                "total_size_bytes": total_size,
                "drive_synced": synced,
                "drive_pending": pending,
                "drive_failed": failed,
            }

    # --- Helpers ---

    @staticmethod
    def _row_to_document(row: sqlite3.Row) -> Document:
        return Document(
            id=row["id"],
            filename=row["filename"],
            original_path=row["original_path"],
            stored_path=row["stored_path"],
            category=row["category"],
            ocr_text=row["ocr_text"] or "",
            date_scanned=row["date_scanned"],
            checksum_sha256=row["checksum_sha256"],
            file_size_bytes=row["file_size_bytes"],
            page_count=row["page_count"],
            tags=row["tags"] or "",
            notes=row["notes"] or "",
            created_at=row["created_at"],
            updated_at=row["updated_at"],
        )
