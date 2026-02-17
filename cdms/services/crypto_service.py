"""Fernet file encryption and decryption."""

import os
from pathlib import Path
import uuid

from cryptography.fernet import Fernet

from cdms.core.config import Config


class CryptoService:
    def __init__(self, config: Config):
        self.config = config
        self._fernet: Fernet | None = None

    def _get_fernet(self) -> Fernet:
        if self._fernet is not None:
            return self._fernet
        key_path = self.config.encryption_key_path
        if key_path.exists():
            key = key_path.read_bytes().strip()
        else:
            key = Fernet.generate_key()
            key_path.write_bytes(key)
            os.chmod(key_path, 0o600)
        self._fernet = Fernet(key)
        return self._fernet

    def encrypt_file(self, source_path: Path) -> tuple[str, int]:
        """Encrypt a file and store it. Returns (stored_filename, original_size)."""
        data = source_path.read_bytes()
        original_size = len(data)
        encrypted = self._get_fernet().encrypt(data)
        stored_name = f"{uuid.uuid4()}.enc"
        dest = self.config.files_dir / stored_name
        dest.write_bytes(encrypted)
        return stored_name, original_size

    def decrypt_file(self, stored_filename: str) -> bytes:
        """Decrypt a stored file and return the original bytes."""
        enc_path = self.config.files_dir / stored_filename
        encrypted = enc_path.read_bytes()
        return self._get_fernet().decrypt(encrypted)

    def delete_file(self, stored_filename: str) -> None:
        """Delete an encrypted file from storage."""
        enc_path = self.config.files_dir / stored_filename
        if enc_path.exists():
            enc_path.unlink()
