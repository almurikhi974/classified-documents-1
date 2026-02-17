"""Test fixtures: in-memory DB, test users, services."""

import sqlite3
import tempfile
from pathlib import Path

import pytest

from cdms.core.config import Config
from cdms.core.database import SCHEMA_SQL
from cdms.core.enums import Classification, Role
from cdms.services.audit_service import AuditService
from cdms.services.auth_service import AuthService
from cdms.services.crypto_service import CryptoService
from cdms.services.document_service import DocumentService
from cdms.models.user import UserRepository
from cdms.models.tag import TagRepository


@pytest.fixture
def tmp_dir(tmp_path):
    """Temporary directory for test data."""
    (tmp_path / "files").mkdir()
    return tmp_path


@pytest.fixture
def config(tmp_dir):
    """Config pointing to temporary directory."""
    cfg = Config(base_dir=tmp_dir)
    cfg.bcrypt_rounds = 4  # Fast for tests
    return cfg


@pytest.fixture
def conn(config):
    """In-memory SQLite connection with schema initialized."""
    c = sqlite3.connect(":memory:")
    c.row_factory = sqlite3.Row
    c.execute("PRAGMA foreign_keys=ON")
    c.executescript(SCHEMA_SQL)
    yield c
    c.close()


@pytest.fixture
def audit(conn):
    return AuditService(conn)


@pytest.fixture
def crypto(config):
    return CryptoService(config)


@pytest.fixture
def auth(conn, config, audit):
    return AuthService(conn, config, audit)


@pytest.fixture
def doc_service(conn, config, audit, crypto):
    return DocumentService(conn, config, audit, crypto)


@pytest.fixture
def user_repo(conn):
    return UserRepository(conn)


@pytest.fixture
def tag_repo(conn):
    return TagRepository(conn)


@pytest.fixture
def admin_user(user_repo, auth):
    """Create an admin user with TS clearance."""
    pw_hash = auth.hash_password("adminpass1")
    return user_repo.create(
        username="testadmin",
        password_hash=pw_hash,
        role=Role.ADMIN,
        clearance_level=Classification.TOP_SECRET,
        full_name="Test Admin",
    )


@pytest.fixture
def analyst_user(user_repo, auth):
    """Create an analyst user with S clearance."""
    pw_hash = auth.hash_password("analystpass1")
    return user_repo.create(
        username="testanalyst",
        password_hash=pw_hash,
        role=Role.ANALYST,
        clearance_level=Classification.SECRET,
        full_name="Test Analyst",
    )


@pytest.fixture
def viewer_user(user_repo, auth):
    """Create a viewer user with C clearance."""
    pw_hash = auth.hash_password("viewerpass1")
    return user_repo.create(
        username="testviewer",
        password_hash=pw_hash,
        role=Role.VIEWER,
        clearance_level=Classification.CONFIDENTIAL,
        full_name="Test Viewer",
    )
