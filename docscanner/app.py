"""Flask application factory."""

import logging
from pathlib import Path

from flask import Flask

from .config import AppConfig, load_config
from .database import Database


def create_app(config: AppConfig = None) -> Flask:
    """Create and configure the Flask application."""
    if config is None:
        config = load_config()

    app = Flask(
        __name__,
        template_folder=str(Path(__file__).parent.parent / "templates"),
        static_folder=str(Path(__file__).parent.parent / "static"),
    )

    app.config["SECRET_KEY"] = config.secret_key
    app.config["MAX_CONTENT_LENGTH"] = 50 * 1024 * 1024  # 50MB max upload

    # Store config and db on app
    app.config["APP_CONFIG"] = config

    # Ensure storage directories exist
    storage = Path(config.storage_dir)
    for subdir in ["documents", "backups", "backups/exports", "backups/encrypted", "db"]:
        (storage / subdir).mkdir(parents=True, exist_ok=True)

    # Initialize database
    db = Database(config.database_path)
    app.config["DB"] = db

    # Set up logging
    logging.basicConfig(
        level=getattr(logging, config.log_level.upper(), logging.INFO),
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    )

    # Register routes
    from .routes import bp
    app.register_blueprint(bp)

    return app
