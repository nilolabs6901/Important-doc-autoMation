"""Google Drive API v3 integration — OAuth2 auth, folder management, file upload."""

import logging
import os
from pathlib import Path
from typing import Optional, Tuple

logger = logging.getLogger(__name__)


class DriveClient:
    """Wrapper around Google Drive API v3."""

    def __init__(self, credentials_file: str, token_file: str, scopes: list):
        self.credentials_file = credentials_file
        self.token_file = token_file
        self.scopes = scopes
        self._service = None

    @property
    def is_configured(self) -> bool:
        """Check if Drive credentials file exists."""
        return Path(self.credentials_file).exists()

    @property
    def is_authenticated(self) -> bool:
        """Check if we have a valid token."""
        return Path(self.token_file).exists()

    def authenticate(self) -> bool:
        """Run OAuth2 authentication flow. Returns True if successful."""
        if not self.is_configured:
            logger.error("No credentials file found at %s", self.credentials_file)
            return False

        try:
            from google_auth_oauthlib.flow import InstalledAppFlow

            flow = InstalledAppFlow.from_client_secrets_file(
                self.credentials_file, self.scopes
            )
            creds = flow.run_local_server(port=0)

            # Save token
            Path(self.token_file).parent.mkdir(parents=True, exist_ok=True)
            with open(self.token_file, "w") as f:
                f.write(creds.to_json())

            self._service = None  # Reset service to pick up new creds
            logger.info("Google Drive authentication successful")
            return True
        except Exception as e:
            logger.error("Authentication failed: %s", e)
            return False

    def _get_service(self):
        """Get or create the Drive API service."""
        if self._service is not None:
            return self._service

        from google.auth.transport.requests import Request
        from google.oauth2.credentials import Credentials
        from googleapiclient.discovery import build

        creds = None
        if Path(self.token_file).exists():
            creds = Credentials.from_authorized_user_file(self.token_file, self.scopes)

        if not creds or not creds.valid:
            if creds and creds.expired and creds.refresh_token:
                creds.refresh(Request())
                with open(self.token_file, "w") as f:
                    f.write(creds.to_json())
            else:
                raise RuntimeError(
                    "Not authenticated. Please run Drive authentication first."
                )

        self._service = build("drive", "v3", credentials=creds)
        return self._service

    def _find_folder(self, name: str, parent_id: Optional[str] = None) -> Optional[str]:
        """Find a folder by name, optionally under a parent."""
        service = self._get_service()
        query = (
            f"name = '{name}' and mimeType = 'application/vnd.google-apps.folder' "
            f"and trashed = false"
        )
        if parent_id:
            query += f" and '{parent_id}' in parents"

        results = service.files().list(
            q=query, spaces="drive", fields="files(id, name)", pageSize=1
        ).execute()

        files = results.get("files", [])
        return files[0]["id"] if files else None

    def _create_folder(self, name: str, parent_id: Optional[str] = None) -> str:
        """Create a folder, return its ID."""
        service = self._get_service()
        metadata = {
            "name": name,
            "mimeType": "application/vnd.google-apps.folder",
        }
        if parent_id:
            metadata["parents"] = [parent_id]

        folder = service.files().create(body=metadata, fields="id").execute()
        logger.info("Created Drive folder '%s' (ID: %s)", name, folder["id"])
        return folder["id"]

    def ensure_folder(self, name: str, parent_id: Optional[str] = None) -> str:
        """Find or create a folder. Returns folder ID."""
        folder_id = self._find_folder(name, parent_id)
        if folder_id:
            return folder_id
        return self._create_folder(name, parent_id)

    def upload_file(
        self,
        file_path: str,
        folder_id: str,
        filename: Optional[str] = None,
    ) -> Tuple[str, Optional[str]]:
        """Upload a file to a Drive folder.

        Returns:
            Tuple of (file_id, md5_checksum)
        """
        from googleapiclient.http import MediaFileUpload

        service = self._get_service()
        path = Path(file_path)
        name = filename or path.name

        # Determine MIME type
        mime_types = {
            ".pdf": "application/pdf",
            ".png": "image/png",
            ".jpg": "image/jpeg",
            ".jpeg": "image/jpeg",
            ".tiff": "image/tiff",
            ".bmp": "image/bmp",
        }
        mime_type = mime_types.get(path.suffix.lower(), "application/octet-stream")

        metadata = {"name": name, "parents": [folder_id]}
        media = MediaFileUpload(file_path, mimetype=mime_type, resumable=True)

        file = service.files().create(
            body=metadata, media_body=media, fields="id, md5Checksum"
        ).execute()

        file_id = file["id"]
        checksum = file.get("md5Checksum")
        logger.info("Uploaded '%s' to Drive (ID: %s)", name, file_id)
        return file_id, checksum

    def upload_document(
        self,
        file_path: str,
        category: str,
        root_folder_name: str = "ImportantDocs",
    ) -> Tuple[str, str, Optional[str]]:
        """Upload a document to the appropriate category folder.

        Returns:
            Tuple of (file_id, folder_id, md5_checksum)
        """
        root_id = self.ensure_folder(root_folder_name)
        category_id = self.ensure_folder(category, root_id)
        file_id, checksum = self.upload_file(file_path, category_id)
        return file_id, category_id, checksum

    def get_file_checksum(self, file_id: str) -> Optional[str]:
        """Get the MD5 checksum of a file on Drive."""
        try:
            service = self._get_service()
            file = service.files().get(
                fileId=file_id, fields="md5Checksum"
            ).execute()
            return file.get("md5Checksum")
        except Exception as e:
            logger.error("Failed to get checksum for %s: %s", file_id, e)
            return None

    def delete_file(self, file_id: str):
        """Move a file to trash on Drive."""
        service = self._get_service()
        service.files().update(fileId=file_id, body={"trashed": True}).execute()
        logger.info("Trashed Drive file %s", file_id)
