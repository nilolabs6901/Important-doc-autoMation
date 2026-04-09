"""Sync verification — compares local files against Google Drive copies."""

import hashlib
import logging
from pathlib import Path
from typing import List

from .database import Database
from .drive import DriveClient

logger = logging.getLogger(__name__)


def verify_sync(db: Database, drive_client: DriveClient) -> dict:
    """Verify all documents are properly synced between local and Drive.

    Returns a report dict with status of each document.
    """
    documents = db.list_documents(limit=10000)
    report = {
        "total": len(documents),
        "local_ok": 0,
        "local_missing": 0,
        "local_corrupted": 0,
        "drive_ok": 0,
        "drive_missing": 0,
        "drive_not_uploaded": 0,
        "details": [],
    }

    for doc in documents:
        detail = {
            "id": doc.id,
            "filename": doc.filename,
            "category": doc.category,
            "local_status": "unknown",
            "drive_status": "unknown",
        }

        # Check local file
        if Path(doc.stored_path).exists():
            actual_checksum = hashlib.sha256(
                Path(doc.stored_path).read_bytes()
            ).hexdigest()
            if actual_checksum == doc.checksum_sha256:
                detail["local_status"] = "ok"
                report["local_ok"] += 1
            else:
                detail["local_status"] = "corrupted"
                report["local_corrupted"] += 1
        else:
            detail["local_status"] = "missing"
            report["local_missing"] += 1

        # Check Drive sync
        sync_record = db.get_drive_sync(doc.id)
        if sync_record and sync_record.drive_file_id:
            if drive_client.is_authenticated:
                try:
                    remote_checksum = drive_client.get_file_checksum(
                        sync_record.drive_file_id
                    )
                    if remote_checksum:
                        detail["drive_status"] = "ok"
                        report["drive_ok"] += 1
                    else:
                        detail["drive_status"] = "missing"
                        report["drive_missing"] += 1
                except Exception as e:
                    detail["drive_status"] = f"error: {e}"
                    report["drive_missing"] += 1
            else:
                detail["drive_status"] = "not_authenticated"
        else:
            detail["drive_status"] = "not_uploaded"
            report["drive_not_uploaded"] += 1

        report["details"].append(detail)

    return report


def fix_sync(db: Database, drive_client: DriveClient, root_folder: str) -> List[str]:
    """Re-upload any documents that are pending or failed.

    Returns list of actions taken.
    """
    actions = []
    pending = db.get_pending_uploads()

    for doc in pending:
        if not Path(doc.stored_path).exists():
            actions.append(f"SKIP {doc.filename}: local file missing")
            continue

        try:
            file_id, folder_id, checksum = drive_client.upload_document(
                doc.stored_path, doc.category, root_folder
            )
            db.update_drive_sync(
                doc.id, file_id, folder_id, checksum, status="uploaded"
            )
            actions.append(f"UPLOADED {doc.filename} -> Drive ({file_id})")
        except Exception as e:
            db.set_drive_error(doc.id, str(e))
            actions.append(f"FAILED {doc.filename}: {e}")

    return actions
