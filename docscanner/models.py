"""Data models for DocScanner."""

from dataclasses import dataclass, field
from enum import Enum
from typing import Optional


class Category(str, Enum):
    TAX = "tax"
    MEDICAL = "medical"
    LEGAL = "legal"
    FINANCIAL = "financial"
    INSURANCE = "insurance"
    IDENTITY = "identity"
    PROPERTY = "property"
    EMPLOYMENT = "employment"
    EDUCATION = "education"
    OTHER = "other"

    @classmethod
    def choices(cls):
        return [(c.value, c.value.title()) for c in cls]

    @classmethod
    def values(cls):
        return [c.value for c in cls]


@dataclass
class Document:
    id: Optional[int] = None
    filename: str = ""
    original_path: str = ""
    stored_path: str = ""
    category: str = "other"
    ocr_text: str = ""
    date_scanned: str = ""
    checksum_sha256: str = ""
    file_size_bytes: int = 0
    page_count: int = 1
    tags: str = ""
    notes: str = ""
    created_at: str = ""
    updated_at: str = ""


@dataclass
class DriveSyncRecord:
    id: Optional[int] = None
    document_id: int = 0
    drive_file_id: Optional[str] = None
    drive_folder_id: Optional[str] = None
    drive_checksum: Optional[str] = None
    upload_status: str = "pending"
    uploaded_at: Optional[str] = None
    verified_at: Optional[str] = None
    last_error: Optional[str] = None


@dataclass
class BackupRecord:
    id: Optional[int] = None
    document_id: int = 0
    backup_type: str = ""
    backup_path: str = ""
    checksum_sha256: str = ""
    encrypted: bool = True
    created_at: str = ""
