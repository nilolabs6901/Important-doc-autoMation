# DocScanner — Important Document Scanner with Google Drive Backup

A mobile-friendly web app to scan, classify, and securely store important documents with automatic Google Drive backup and encrypted local storage.

## Features

- **Phone Camera Capture** — Take a photo of any document directly from your phone
- **OCR Text Extraction** — Automatically reads text from PDFs and images using Tesseract
- **Smart Classification** — Auto-categorizes documents (tax, medical, legal, financial, insurance, identity, etc.)
- **Google Drive Sync** — Automatically uploads to organized folders in your Google Drive
- **Encrypted Backups** — Local AES-encrypted backups of every document
- **Full Export** — Create encrypted archive exports for offline storage
- **Full-Text Search** — Search across all your document text
- **Integrity Verification** — Verify checksums between local, encrypted, and Drive copies

## Quick Start

### 1. Install System Dependencies

```bash
sudo apt install tesseract-ocr poppler-utils
```

### 2. Install Python Dependencies

```bash
pip install -r requirements.txt
```

### 3. Run the App

```bash
python run.py
```

Open http://localhost:5000 on your phone or computer.

### 4. (Optional) Connect Google Drive

1. Go to the [Google Cloud Console](https://console.cloud.google.com/apis/credentials)
2. Create a project and enable the Google Drive API
3. Create OAuth 2.0 credentials (Desktop app type)
4. Download the JSON and save it as `credentials/client_secret.json`
5. Go to Settings > Google Drive in the app and click "Connect"

### 5. (Optional) Enable Auto-Encrypted Backups

Set a backup passphrase as an environment variable:

```bash
export DOCSCANNER_BACKUP_KEY="your-strong-passphrase"
python run.py
```

## Usage

1. **Upload** — Tap "Scan Document" on the dashboard, take a photo or choose a file
2. **Review** — The app extracts text, auto-classifies the document, and shows you the result
3. **Browse** — View all documents by category in the Documents page
4. **Search** — Find any document by searching its text content
5. **Backup** — Go to Settings > Backup to create encrypted exports

## Document Categories

| Category | Example Documents |
|----------|------------------|
| Tax | W-2s, 1099s, tax returns |
| Medical | Lab results, prescriptions, health records |
| Legal | Contracts, notarized documents, wills |
| Financial | Bank statements, invoices, receipts |
| Insurance | Policies, claims, coverage documents |
| Identity | Passports, driver's licenses, birth certificates |
| Property | Deeds, mortgages, leases |
| Employment | Offer letters, pay stubs, W-2s |
| Education | Transcripts, diplomas, certificates |

## Backup Strategy (4 Layers)

1. **Local Storage** — Documents stored in `storage/documents/` with SHA-256 verification
2. **Encrypted Backup** — AES-encrypted copies via Fernet (passphrase-derived key)
3. **Google Drive** — Automatic cloud upload with checksum verification
4. **Full Export** — Encrypted `.tar.gz.enc` archive for external/offline storage

## Configuration

Edit `config.yaml` or use environment variables:

| Env Variable | Description |
|-------------|-------------|
| `DOCSCANNER_STORAGE_DIR` | Local storage directory |
| `DOCSCANNER_SECRET_KEY` | Flask secret key |
| `DOCSCANNER_BACKUP_KEY` | Backup encryption passphrase |
| `DOCSCANNER_LOG_LEVEL` | Logging level (DEBUG, INFO, etc.) |
| `DOCSCANNER_DB_PATH` | SQLite database path |

## Project Structure

```
docscanner/         # Python package
  app.py            # Flask app factory
  routes.py         # Web routes
  scanner.py        # OCR engine
  classifier.py     # Document classification
  drive.py          # Google Drive integration
  backup.py         # Encryption & export
  sync.py           # Integrity verification
  database.py       # SQLite database
  models.py         # Data models
  config.py         # Configuration
templates/          # HTML templates
static/             # CSS & JavaScript
storage/            # Local document storage (gitignored)
credentials/        # OAuth tokens (gitignored)
```

## Tech Stack

- **Python 3.11+** with Flask
- **Tesseract OCR** for text extraction
- **Google Drive API v3** for cloud storage
- **SQLite** with FTS5 for full-text search
- **Fernet (AES)** for encrypted backups
