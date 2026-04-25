"""Flask routes — web interface for document scanning and management."""

import logging
import os
import shutil
from datetime import datetime, timezone
from pathlib import Path

from flask import (
    Blueprint,
    current_app,
    flash,
    jsonify,
    redirect,
    render_template,
    request,
    send_file,
    url_for,
)

from .backup import create_encrypted_backup, create_full_export
from .classifier import classify_document
from .drive import DriveClient
from .models import Category
from .notifications import TelegramNotifier
from .scanner import compute_checksum, scan_document

logger = logging.getLogger(__name__)
bp = Blueprint("main", __name__)


def _get_db():
    return current_app.config["DB"]


def _get_config():
    return current_app.config["APP_CONFIG"]


def _get_drive_client():
    cfg = _get_config()
    return DriveClient(
        credentials_file=cfg.drive_credentials_file,
        token_file=cfg.drive_token_file,
        scopes=cfg.drive_scopes,
    )


def _get_notifier():
    cfg = _get_config()
    return TelegramNotifier(cfg.telegram_bot_token, cfg.telegram_chat_id)


# --- Health Check ---

@bp.route("/health")
def health():
    db = _get_db()
    try:
        count = db.count_documents()
        drive = _get_drive_client()
        return jsonify({
            "status": "healthy",
            "documents": count,
            "drive_configured": drive.is_configured,
            "drive_authenticated": drive.is_authenticated,
        })
    except Exception as e:
        return jsonify({"status": "unhealthy", "error": str(e)}), 500


# --- Dashboard ---

@bp.route("/")
def index():
    db = _get_db()
    stats = db.get_stats()
    recent = db.list_documents(limit=10)
    return render_template("index.html", stats=stats, recent=recent)


# --- Upload ---

@bp.route("/upload", methods=["GET", "POST"])
def upload():
    if request.method == "GET":
        return render_template("upload.html", categories=Category.choices())

    # Handle file upload
    if "file" not in request.files:
        flash("No file selected", "error")
        return redirect(url_for("main.upload"))

    file = request.files["file"]
    if file.filename == "":
        flash("No file selected", "error")
        return redirect(url_for("main.upload"))

    cfg = _get_config()
    ext = Path(file.filename).suffix.lower()

    if ext not in cfg.supported_formats:
        flash(f"Unsupported file format: {ext}. Supported: {', '.join(cfg.supported_formats)}", "error")
        return redirect(url_for("main.upload"))

    try:
        # Save uploaded file to temp location
        upload_dir = os.path.join(cfg.storage_dir, "documents", "_uploads")
        os.makedirs(upload_dir, exist_ok=True)
        temp_path = os.path.join(upload_dir, file.filename)
        file.save(temp_path)

        # Compute checksum
        checksum = compute_checksum(temp_path)
        file_size = os.path.getsize(temp_path)

        # OCR scan
        ocr_text, page_count = scan_document(
            temp_path,
            tesseract_cmd=cfg.tesseract_cmd,
            languages=cfg.languages,
            pdf_dpi=cfg.pdf_dpi,
        )

        # Classify
        override_category = request.form.get("category", "").strip()
        if override_category and override_category != "auto":
            category = override_category
            confidence = 1.0
        else:
            category, confidence = classify_document(
                ocr_text,
                threshold=cfg.confidence_threshold,
                custom_keywords=cfg.custom_keywords,
            )

        # Move to category folder
        cat_dir = os.path.join(cfg.storage_dir, "documents", category)
        os.makedirs(cat_dir, exist_ok=True)
        stored_path = os.path.join(cat_dir, file.filename)

        # Handle filename collisions
        if os.path.exists(stored_path):
            stem = Path(file.filename).stem
            counter = 1
            while os.path.exists(stored_path):
                stored_path = os.path.join(cat_dir, f"{stem}_{counter}{ext}")
                counter += 1

        shutil.move(temp_path, stored_path)

        # Create database record
        from .models import Document
        now = datetime.now(timezone.utc).isoformat()
        doc = Document(
            filename=Path(stored_path).name,
            original_path=file.filename,
            stored_path=stored_path,
            category=category,
            ocr_text=ocr_text,
            date_scanned=now,
            checksum_sha256=checksum,
            file_size_bytes=file_size,
            page_count=page_count,
            tags=request.form.get("tags", ""),
            notes=request.form.get("notes", ""),
        )

        db = _get_db()
        doc_id = db.insert_document(doc)

        # Auto-upload to Google Drive
        drive_synced = False
        drive = _get_drive_client()
        if drive.is_authenticated:
            try:
                file_id, folder_id, drive_checksum = drive.upload_document(
                    stored_path, category, cfg.drive_root_folder_name
                )
                db.update_drive_sync(doc_id, file_id, folder_id, drive_checksum)
                drive_synced = True
                flash("Document uploaded and synced to Google Drive!", "success")
            except Exception as e:
                db.set_drive_error(doc_id, str(e))
                logger.error("Drive upload failed: %s", e)
                flash(f"Saved locally. Drive upload failed: {e}", "warning")
                notifier = _get_notifier()
                notifier.notify_drive_failure(doc.filename, str(e))
        else:
            flash("Document saved locally. Connect Google Drive in Settings to enable cloud backup.", "info")

        # Auto-encrypt backup
        encrypted = False
        passphrase = os.environ.get("DOCSCANNER_BACKUP_KEY")
        if cfg.auto_encrypt and passphrase:
            try:
                backup_path, backup_checksum = create_encrypted_backup(
                    stored_path, doc_id,
                    os.path.join(cfg.storage_dir, "backups"),
                    passphrase, cfg.encryption_salt_file,
                )
                from .models import BackupRecord
                db.insert_backup(BackupRecord(
                    document_id=doc_id,
                    backup_type="encrypted_local",
                    backup_path=backup_path,
                    checksum_sha256=backup_checksum,
                    encrypted=True,
                ))
                encrypted = True
            except Exception as e:
                logger.error("Auto-backup failed: %s", e)

        # Telegram notification
        notifier = _get_notifier()
        notifier.notify_document_scanned(
            filename=doc.filename,
            category=category,
            page_count=page_count,
            drive_synced=drive_synced,
            encrypted=encrypted,
        )

        return redirect(url_for("main.document_detail", doc_id=doc_id))

    except Exception as e:
        logger.exception("Upload failed")
        flash(f"Upload failed: {e}", "error")
        return redirect(url_for("main.upload"))


@bp.route("/api/upload", methods=["POST"])
def api_upload():
    """JSON API endpoint for programmatic uploads."""
    if "file" not in request.files:
        return jsonify({"error": "No file provided"}), 400

    # Reuse the upload logic but return JSON
    file = request.files["file"]
    if file.filename == "":
        return jsonify({"error": "No file selected"}), 400

    cfg = _get_config()
    ext = Path(file.filename).suffix.lower()
    if ext not in cfg.supported_formats:
        return jsonify({"error": f"Unsupported format: {ext}"}), 400

    try:
        upload_dir = os.path.join(cfg.storage_dir, "documents", "_uploads")
        os.makedirs(upload_dir, exist_ok=True)
        temp_path = os.path.join(upload_dir, file.filename)
        file.save(temp_path)

        checksum = compute_checksum(temp_path)
        file_size = os.path.getsize(temp_path)

        ocr_text, page_count = scan_document(
            temp_path, tesseract_cmd=cfg.tesseract_cmd,
            languages=cfg.languages, pdf_dpi=cfg.pdf_dpi,
        )

        category_override = request.form.get("category", "")
        if category_override and category_override != "auto":
            category = category_override
        else:
            category, _ = classify_document(ocr_text, threshold=cfg.confidence_threshold)

        cat_dir = os.path.join(cfg.storage_dir, "documents", category)
        os.makedirs(cat_dir, exist_ok=True)
        stored_path = os.path.join(cat_dir, file.filename)
        if os.path.exists(stored_path):
            stem = Path(file.filename).stem
            counter = 1
            while os.path.exists(stored_path):
                stored_path = os.path.join(cat_dir, f"{stem}_{counter}{ext}")
                counter += 1

        shutil.move(temp_path, stored_path)

        from .models import Document
        now = datetime.now(timezone.utc).isoformat()
        doc = Document(
            filename=Path(stored_path).name,
            original_path=file.filename,
            stored_path=stored_path,
            category=category,
            ocr_text=ocr_text,
            date_scanned=now,
            checksum_sha256=checksum,
            file_size_bytes=file_size,
            page_count=page_count,
            tags=request.form.get("tags", ""),
            notes=request.form.get("notes", ""),
        )
        db = _get_db()
        doc_id = db.insert_document(doc)

        return jsonify({
            "id": doc_id,
            "filename": doc.filename,
            "category": category,
            "ocr_text_preview": ocr_text[:200],
            "page_count": page_count,
        }), 201

    except Exception as e:
        logger.exception("API upload failed")
        return jsonify({"error": str(e)}), 500


# --- Documents ---

@bp.route("/documents")
def documents():
    db = _get_db()
    category = request.args.get("category")
    page = int(request.args.get("page", 1))
    per_page = 20
    offset = (page - 1) * per_page

    docs = db.list_documents(category=category, limit=per_page, offset=offset)
    total = db.count_documents(category=category)
    total_pages = (total + per_page - 1) // per_page

    return render_template(
        "documents.html",
        documents=docs,
        categories=Category.choices(),
        selected_category=category,
        page=page,
        total_pages=total_pages,
        total=total,
    )


@bp.route("/documents/<int:doc_id>")
def document_detail(doc_id):
    db = _get_db()
    doc = db.get_document(doc_id)
    if not doc:
        flash("Document not found", "error")
        return redirect(url_for("main.documents"))

    sync = db.get_drive_sync(doc_id)
    backups = db.get_backups_for_document(doc_id)

    return render_template(
        "document_detail.html",
        doc=doc,
        sync=sync,
        backups=backups,
        categories=Category.choices(),
    )


@bp.route("/documents/<int:doc_id>/recategorize", methods=["POST"])
def recategorize(doc_id):
    db = _get_db()
    new_category = request.form.get("category")
    if new_category and new_category in Category.values():
        doc = db.get_document(doc_id)
        if doc:
            # Move file to new category folder
            cfg = _get_config()
            new_dir = os.path.join(cfg.storage_dir, "documents", new_category)
            os.makedirs(new_dir, exist_ok=True)
            new_path = os.path.join(new_dir, doc.filename)
            if os.path.exists(doc.stored_path):
                shutil.move(doc.stored_path, new_path)
            db.update_document_category(doc_id, new_category)
            flash(f"Recategorized to {new_category}", "success")
    return redirect(url_for("main.document_detail", doc_id=doc_id))


@bp.route("/documents/<int:doc_id>/delete", methods=["POST"])
def delete_document(doc_id):
    db = _get_db()
    doc = db.get_document(doc_id)
    if doc:
        if os.path.exists(doc.stored_path):
            os.remove(doc.stored_path)
        db.delete_document(doc_id)
        flash(f"Deleted {doc.filename}", "success")
    return redirect(url_for("main.documents"))


# --- Search ---

@bp.route("/search")
def search():
    query = request.args.get("q", "").strip()
    results = []
    if query:
        db = _get_db()
        results = db.search_documents(query)
    return render_template("search.html", query=query, results=results)


# --- Drive ---

@bp.route("/drive/status")
def drive_status():
    db = _get_db()
    drive = _get_drive_client()
    stats = db.get_stats()
    return render_template(
        "settings.html",
        drive_configured=drive.is_configured,
        drive_authenticated=drive.is_authenticated,
        stats=stats,
        active_tab="drive",
    )


@bp.route("/drive/sync", methods=["POST"])
def drive_sync():
    from .sync import fix_sync
    db = _get_db()
    cfg = _get_config()
    drive = _get_drive_client()

    if not drive.is_authenticated:
        flash("Google Drive not authenticated. Please set up in Settings.", "error")
        return redirect(url_for("main.settings"))

    actions = fix_sync(db, drive, cfg.drive_root_folder_name)
    for action in actions:
        flash(action, "info")

    return redirect(url_for("main.drive_status"))


@bp.route("/drive/auth", methods=["POST"])
def drive_auth():
    drive = _get_drive_client()
    if drive.authenticate():
        flash("Google Drive connected successfully!", "success")
    else:
        flash("Authentication failed. Make sure client_secret.json is in the credentials folder.", "error")
    return redirect(url_for("main.settings"))


# --- Backup ---

@bp.route("/backup/export", methods=["POST"])
def backup_export():
    passphrase = request.form.get("passphrase", "").strip()
    if not passphrase:
        passphrase = os.environ.get("DOCSCANNER_BACKUP_KEY")
    if not passphrase:
        flash("Please provide a backup passphrase", "error")
        return redirect(url_for("main.settings"))

    cfg = _get_config()
    try:
        archive_path = create_full_export(
            cfg.storage_dir, cfg.database_path,
            cfg.export_dir, passphrase, cfg.encryption_salt_file,
        )
        flash(f"Export created: {Path(archive_path).name}", "success")
        notifier = _get_notifier()
        notifier.notify_backup_export(Path(archive_path).name)
    except Exception as e:
        flash(f"Export failed: {e}", "error")

    return redirect(url_for("main.settings"))


@bp.route("/backup/verify")
def backup_verify():
    from .sync import verify_sync
    db = _get_db()
    drive = _get_drive_client()
    report = verify_sync(db, drive)
    return render_template("settings.html", verify_report=report, active_tab="backup")


# --- Settings ---

@bp.route("/settings")
def settings():
    drive = _get_drive_client()
    db = _get_db()
    stats = db.get_stats()
    return render_template(
        "settings.html",
        drive_configured=drive.is_configured,
        drive_authenticated=drive.is_authenticated,
        stats=stats,
        active_tab=request.args.get("tab", "general"),
    )
