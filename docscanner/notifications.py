"""Telegram notification — sends alerts when documents are scanned, backed up, or fail."""

import logging
import urllib.request
import urllib.parse
import json
from typing import Optional

logger = logging.getLogger(__name__)


class TelegramNotifier:
    """Sends notifications via Telegram Bot API (no extra dependencies)."""

    def __init__(self, bot_token: Optional[str], chat_id: Optional[str]):
        self.bot_token = bot_token
        self.chat_id = chat_id

    @property
    def is_configured(self) -> bool:
        return bool(self.bot_token and self.chat_id)

    def send(self, message: str) -> bool:
        if not self.is_configured:
            return False

        url = f"https://api.telegram.org/bot{self.bot_token}/sendMessage"
        payload = json.dumps({
            "chat_id": self.chat_id,
            "text": message,
            "parse_mode": "Markdown",
            "disable_web_page_preview": True,
        }).encode()

        req = urllib.request.Request(
            url, data=payload,
            headers={"Content-Type": "application/json"},
        )

        try:
            with urllib.request.urlopen(req, timeout=10) as resp:
                if resp.status == 200:
                    return True
                logger.warning("Telegram API returned %d", resp.status)
                return False
        except Exception as e:
            logger.error("Telegram notification failed: %s", e)
            return False

    def notify_document_scanned(
        self,
        filename: str,
        category: str,
        page_count: int,
        drive_synced: bool,
        encrypted: bool,
    ):
        status_parts = []
        if drive_synced:
            status_parts.append("Drive: synced")
        else:
            status_parts.append("Drive: pending")
        if encrypted:
            status_parts.append("Backup: encrypted")

        self.send(
            f"*DocScanner* — New document saved\n\n"
            f"*File:* `{filename}`\n"
            f"*Category:* {category}\n"
            f"*Pages:* {page_count}\n"
            f"*Status:* {' | '.join(status_parts)}"
        )

    def notify_drive_failure(self, filename: str, error: str):
        self.send(
            f"*DocScanner* — Drive upload failed\n\n"
            f"*File:* `{filename}`\n"
            f"*Error:* {error}\n\n"
            f"Document is saved locally. Re-sync from Settings."
        )

    def notify_backup_export(self, archive_name: str):
        self.send(
            f"*DocScanner* — Full export created\n\n"
            f"*Archive:* `{archive_name}`\n"
            f"Store this file somewhere safe (external drive, second cloud)."
        )
