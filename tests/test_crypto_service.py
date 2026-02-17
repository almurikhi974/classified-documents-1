"""Tests for crypto_service."""

from pathlib import Path

import pytest


class TestCryptoService:
    def test_encrypt_decrypt_roundtrip(self, crypto, tmp_dir):
        # Create a test file
        test_file = tmp_dir / "test.txt"
        test_file.write_bytes(b"Hello, classified world!")

        stored_name, size = crypto.encrypt_file(test_file)
        assert size == len(b"Hello, classified world!")
        assert stored_name.endswith(".enc")

        # Encrypted file should differ from original
        enc_path = tmp_dir / "files" / stored_name
        assert enc_path.exists()
        assert enc_path.read_bytes() != b"Hello, classified world!"

        # Decrypt and verify
        decrypted = crypto.decrypt_file(stored_name)
        assert decrypted == b"Hello, classified world!"

    def test_delete_file(self, crypto, tmp_dir):
        test_file = tmp_dir / "test2.txt"
        test_file.write_bytes(b"Delete me")

        stored_name, _ = crypto.encrypt_file(test_file)
        enc_path = tmp_dir / "files" / stored_name
        assert enc_path.exists()

        crypto.delete_file(stored_name)
        assert not enc_path.exists()

    def test_key_persistence(self, config, tmp_dir):
        from cdms.services.crypto_service import CryptoService

        crypto1 = CryptoService(config)
        test_file = tmp_dir / "persist.txt"
        test_file.write_bytes(b"Persistent data")
        stored, _ = crypto1.encrypt_file(test_file)

        # New instance should use same key
        crypto2 = CryptoService(config)
        decrypted = crypto2.decrypt_file(stored)
        assert decrypted == b"Persistent data"
