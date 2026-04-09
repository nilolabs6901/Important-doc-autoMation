"""Backup system — encryption, full export, and restore."""

import hashlib
import json
import logging
import os
import shutil
import tarfile
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

from cryptography.fernet import Fernet
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC
import base64

logger = logging.getLogger(__name__)


def _get_salt(salt_file: str) -> bytes:
    """Get or create the encryption salt."""
    path = Path(salt_file)
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        return path.read_bytes()
    salt = os.urandom(16)
    path.write_bytes(salt)
    logger.info("Generated new encryption salt at %s", salt_file)
    return salt


def derive_key(passphrase: str, salt_file: str) -> bytes:
    """Derive a Fernet encryption key from a passphrase using PBKDF2."""
    salt = _get_salt(salt_file)
    kdf = PBKDF2HMAC(
        algorithm=hashes.SHA256(),
        length=32,
        salt=salt,
        iterations=480000,
    )
    key = base64.urlsafe_b64encode(kdf.derive(passphrase.encode()))
    return key


def encrypt_file(source_path: str, dest_path: str, passphrase: str, salt_file: str) -> str:
    """Encrypt a file using Fernet. Returns checksum of encrypted file."""
    key = derive_key(passphrase, salt_file)
    f = Fernet(key)

    with open(source_path, "rb") as src:
        data = src.read()

    encrypted = f.encrypt(data)

    Path(dest_path).parent.mkdir(parents=True, exist_ok=True)
    with open(dest_path, "wb") as dst:
        dst.write(encrypted)

    checksum = hashlib.sha256(encrypted).hexdigest()
    logger.info("Encrypted %s -> %s", source_path, dest_path)
    return checksum


def decrypt_file(source_path: str, dest_path: str, passphrase: str, salt_file: str):
    """Decrypt a Fernet-encrypted file."""
    key = derive_key(passphrase, salt_file)
    f = Fernet(key)

    with open(source_path, "rb") as src:
        encrypted = src.read()

    decrypted = f.decrypt(encrypted)

    Path(dest_path).parent.mkdir(parents=True, exist_ok=True)
    with open(dest_path, "wb") as dst:
        dst.write(decrypted)

    logger.info("Decrypted %s -> %s", source_path, dest_path)


def create_encrypted_backup(
    document_path: str,
    document_id: int,
    backup_dir: str,
    passphrase: str,
    salt_file: str,
) -> tuple:
    """Create an encrypted backup of a single document.

    Returns:
        Tuple of (backup_path, checksum)
    """
    checksum_short = hashlib.sha256(
        Path(document_path).read_bytes()
    ).hexdigest()[:12]
    backup_filename = f"doc_{document_id}_{checksum_short}.enc"
    backup_path = os.path.join(backup_dir, "encrypted", backup_filename)

    Path(backup_path).parent.mkdir(parents=True, exist_ok=True)
    checksum = encrypt_file(document_path, backup_path, passphrase, salt_file)
    return backup_path, checksum


def create_full_export(
    storage_dir: str,
    db_path: str,
    export_dir: str,
    passphrase: str,
    salt_file: str,
) -> str:
    """Create a full encrypted export archive of all documents + database.

    Returns path to the encrypted archive.
    """
    Path(export_dir).mkdir(parents=True, exist_ok=True)
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    archive_name = f"docscanner_export_{timestamp}"

    # Create tar.gz first
    with tempfile.NamedTemporaryFile(suffix=".tar.gz", delete=False) as tmp:
        tar_path = tmp.name

    try:
        with tarfile.open(tar_path, "w:gz") as tar:
            # Add documents directory
            docs_dir = os.path.join(storage_dir, "documents")
            if os.path.exists(docs_dir):
                tar.add(docs_dir, arcname="documents")

            # Add database
            if os.path.exists(db_path):
                tar.add(db_path, arcname="docscanner.db")

            # Add manifest
            manifest = _build_manifest(docs_dir, db_path)
            manifest_path = os.path.join(tempfile.gettempdir(), "manifest.json")
            with open(manifest_path, "w") as f:
                json.dump(manifest, f, indent=2)
            tar.add(manifest_path, arcname="manifest.json")
            os.unlink(manifest_path)

        # Encrypt the archive
        encrypted_path = os.path.join(export_dir, f"{archive_name}.tar.gz.enc")
        encrypt_file(tar_path, encrypted_path, passphrase, salt_file)
        logger.info("Created full export at %s", encrypted_path)
        return encrypted_path
    finally:
        if os.path.exists(tar_path):
            os.unlink(tar_path)


def restore_from_export(
    archive_path: str,
    storage_dir: str,
    passphrase: str,
    salt_file: str,
):
    """Restore documents and database from an encrypted export archive."""
    with tempfile.NamedTemporaryFile(suffix=".tar.gz", delete=False) as tmp:
        tar_path = tmp.name

    try:
        # Decrypt
        decrypt_file(archive_path, tar_path, passphrase, salt_file)

        # Extract
        with tarfile.open(tar_path, "r:gz") as tar:
            # Security: check for path traversal
            for member in tar.getmembers():
                if member.name.startswith("/") or ".." in member.name:
                    raise ValueError(f"Unsafe path in archive: {member.name}")
            tar.extractall(path=storage_dir)

        # Verify manifest
        manifest_path = os.path.join(storage_dir, "manifest.json")
        if os.path.exists(manifest_path):
            with open(manifest_path) as f:
                manifest = json.load(f)
            _verify_manifest(manifest, storage_dir)
            os.unlink(manifest_path)

        logger.info("Restored from export: %s", archive_path)
    finally:
        if os.path.exists(tar_path):
            os.unlink(tar_path)


def _build_manifest(docs_dir: str, db_path: str) -> dict:
    """Build a manifest of all files with checksums."""
    manifest = {
        "created_at": datetime.now(timezone.utc).isoformat(),
        "files": [],
    }

    if os.path.exists(docs_dir):
        for root, _, files in os.walk(docs_dir):
            for fname in files:
                fpath = os.path.join(root, fname)
                rel_path = os.path.relpath(fpath, os.path.dirname(docs_dir))
                checksum = hashlib.sha256(Path(fpath).read_bytes()).hexdigest()
                manifest["files"].append({
                    "path": rel_path,
                    "checksum_sha256": checksum,
                    "size": os.path.getsize(fpath),
                })

    if os.path.exists(db_path):
        checksum = hashlib.sha256(Path(db_path).read_bytes()).hexdigest()
        manifest["files"].append({
            "path": "docscanner.db",
            "checksum_sha256": checksum,
            "size": os.path.getsize(db_path),
        })

    return manifest


def _verify_manifest(manifest: dict, storage_dir: str):
    """Verify restored files against manifest checksums."""
    errors = []
    for entry in manifest.get("files", []):
        fpath = os.path.join(storage_dir, entry["path"])
        if not os.path.exists(fpath):
            errors.append(f"Missing: {entry['path']}")
            continue
        actual = hashlib.sha256(Path(fpath).read_bytes()).hexdigest()
        if actual != entry["checksum_sha256"]:
            errors.append(f"Checksum mismatch: {entry['path']}")

    if errors:
        logger.warning("Manifest verification issues: %s", errors)
    else:
        logger.info("All files verified against manifest")
