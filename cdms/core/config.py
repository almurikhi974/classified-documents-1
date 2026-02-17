"""Configuration and path management."""

import os
from pathlib import Path


class Config:
    """Application configuration with runtime paths."""

    def __init__(self, base_dir: Path | None = None):
        self.base_dir = base_dir or Path(os.environ.get("CDMS_DATA_DIR", Path.cwd() / "data"))
        self.db_path = self.base_dir / "cdms.db"
        self.files_dir = self.base_dir / "files"
        self.encryption_key_path = self.base_dir / ".encryption_key"
        self.session_path = self.base_dir / ".session"
        self.session_expiry_hours = 8
        self.bcrypt_rounds = 12
        self.default_admin_username = "admin"
        self.default_admin_password = "changeme"

    def ensure_dirs(self):
        """Create data directories if they don't exist."""
        self.base_dir.mkdir(parents=True, exist_ok=True)
        self.files_dir.mkdir(parents=True, exist_ok=True)
