"""Configuration loader — reads config.yaml with environment variable overrides."""

import os
import secrets
from dataclasses import dataclass, field
from pathlib import Path
from typing import List, Optional

import yaml


@dataclass
class AppConfig:
    name: str = "DocScanner"
    storage_dir: str = "./storage"
    log_level: str = "INFO"
    secret_key: str = ""

    # Scanner
    tesseract_cmd: Optional[str] = None
    languages: List[str] = field(default_factory=lambda: ["eng"])
    pdf_dpi: int = 300
    supported_formats: List[str] = field(
        default_factory=lambda: [".pdf", ".png", ".jpg", ".jpeg", ".tiff", ".bmp"]
    )

    # Classifier
    confidence_threshold: float = 0.3
    custom_keywords: dict = field(default_factory=dict)

    # Drive
    drive_root_folder_name: str = "ImportantDocs"
    drive_credentials_file: str = "./credentials/client_secret.json"
    drive_token_file: str = "./credentials/token.json"
    drive_organize_by_year: bool = False
    drive_scopes: List[str] = field(
        default_factory=lambda: ["https://www.googleapis.com/auth/drive.file"]
    )

    # Backup
    encryption_salt_file: str = "./credentials/salt.bin"
    auto_encrypt: bool = True
    export_dir: str = "./storage/backups/exports"
    max_versions: int = 10

    # Telegram
    telegram_bot_token: str = ""
    telegram_chat_id: str = ""

    # Database
    database_path: str = "./storage/db/docscanner.db"


def load_config(config_path: str = "config.yaml") -> AppConfig:
    """Load configuration from YAML file with environment variable overrides."""
    data = {}
    config_file = Path(config_path)
    if config_file.exists():
        with open(config_file) as f:
            raw = yaml.safe_load(f) or {}

        # Flatten nested YAML into flat config
        app = raw.get("app", {})
        scanner = raw.get("scanner", {})
        classifier = raw.get("classifier", {})
        drive = raw.get("drive", {})
        backup = raw.get("backup", {})
        database = raw.get("database", {})

        data = {
            "name": app.get("name", "DocScanner"),
            "storage_dir": app.get("storage_dir", "./storage"),
            "log_level": app.get("log_level", "INFO"),
            "secret_key": app.get("secret_key", "change-me-in-production"),
            "tesseract_cmd": scanner.get("tesseract_cmd"),
            "languages": scanner.get("languages", ["eng"]),
            "pdf_dpi": scanner.get("pdf_dpi", 300),
            "supported_formats": scanner.get("supported_formats", []),
            "confidence_threshold": classifier.get("confidence_threshold", 0.3),
            "custom_keywords": classifier.get("custom_keywords", {}),
            "drive_root_folder_name": drive.get("root_folder_name", "ImportantDocs"),
            "drive_credentials_file": drive.get("credentials_file", "./credentials/client_secret.json"),
            "drive_token_file": drive.get("token_file", "./credentials/token.json"),
            "drive_organize_by_year": drive.get("organize_by_year", False),
            "drive_scopes": drive.get("scopes", []),
            "encryption_salt_file": backup.get("encryption_salt_file", "./credentials/salt.bin"),
            "auto_encrypt": backup.get("auto_encrypt", True),
            "export_dir": backup.get("export_dir", "./storage/backups/exports"),
            "max_versions": backup.get("max_versions", 10),
            "database_path": database.get("path", "./storage/db/docscanner.db"),
            "telegram_bot_token": raw.get("telegram", {}).get("bot_token", ""),
            "telegram_chat_id": raw.get("telegram", {}).get("chat_id", ""),
        }

    # Environment variable overrides
    env_map = {
        "DOCSCANNER_STORAGE_DIR": "storage_dir",
        "DOCSCANNER_LOG_LEVEL": "log_level",
        "DOCSCANNER_SECRET_KEY": "secret_key",
        "DOCSCANNER_DB_PATH": "database_path",
        "DOCSCANNER_DRIVE_ROOT": "drive_root_folder_name",
        "DOCSCANNER_TELEGRAM_BOT_TOKEN": "telegram_bot_token",
        "DOCSCANNER_TELEGRAM_CHAT_ID": "telegram_chat_id",
    }
    for env_key, config_key in env_map.items():
        val = os.environ.get(env_key)
        if val is not None:
            data[config_key] = val

    config = AppConfig(**data)
    if not config.secret_key or config.secret_key == "change-me-in-production":
        config.secret_key = secrets.token_hex(32)
    return config
