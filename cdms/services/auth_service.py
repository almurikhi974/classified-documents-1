"""Authentication and session management."""

import os
import secrets
import sqlite3
from datetime import datetime, timedelta, timezone

import bcrypt

from cdms.core.config import Config
from cdms.core.enums import AuditAction
from cdms.core.exceptions import AuthenticationError, SessionExpiredError
from cdms.models.user import User, UserRepository
from cdms.services.audit_service import AuditService


class AuthService:
    def __init__(self, conn: sqlite3.Connection, config: Config, audit: AuditService):
        self.conn = conn
        self.config = config
        self.user_repo = UserRepository(conn)
        self.audit = audit

    def login(self, username: str, password: str) -> User:
        """Authenticate user and create session."""
        try:
            user = self.user_repo.get_by_username(username)
        except Exception:
            self.audit.log(AuditAction.LOGIN_FAILED, resource=f"username={username}")
            raise AuthenticationError("Invalid username or password")

        if not user.is_active:
            self.audit.log(AuditAction.LOGIN_FAILED, resource=f"username={username}")
            raise AuthenticationError("Account is deactivated")

        if not bcrypt.checkpw(password.encode(), user.password_hash.encode()):
            self.audit.log(
                AuditAction.LOGIN_FAILED, user=user, resource=f"username={username}"
            )
            raise AuthenticationError("Invalid username or password")

        # Create session
        token = secrets.token_hex(32)
        expires_at = datetime.now(timezone.utc) + timedelta(hours=self.config.session_expiry_hours)
        self.conn.execute(
            "INSERT INTO sessions (user_id, token, expires_at) VALUES (?, ?, ?)",
            (user.id, token, expires_at.isoformat()),
        )
        self.conn.commit()

        # Write session token to file
        self.config.session_path.write_text(token)
        os.chmod(self.config.session_path, 0o600)

        self.audit.log(AuditAction.LOGIN, user=user)
        return user

    def logout(self) -> None:
        """Destroy current session."""
        token = self._read_session_token()
        if token:
            row = self.conn.execute(
                "SELECT user_id FROM sessions WHERE token = ?", (token,)
            ).fetchone()
            if row:
                try:
                    user = self.user_repo.get_by_id(row["user_id"])
                    self.audit.log(AuditAction.LOGOUT, user=user)
                except Exception:
                    pass
            self.conn.execute("DELETE FROM sessions WHERE token = ?", (token,))
            self.conn.commit()
        if self.config.session_path.exists():
            self.config.session_path.unlink()

    def get_current_user(self) -> User:
        """Get the currently authenticated user from session."""
        token = self._read_session_token()
        if not token:
            raise AuthenticationError("Not logged in. Run 'cdms login' first.")

        row = self.conn.execute(
            "SELECT user_id, expires_at FROM sessions WHERE token = ?", (token,)
        ).fetchone()
        if row is None:
            self._cleanup_session_file()
            raise AuthenticationError("Session invalid. Run 'cdms login' again.")

        expires_at = datetime.fromisoformat(row["expires_at"]).replace(tzinfo=timezone.utc)
        if datetime.now(timezone.utc) > expires_at:
            self.conn.execute("DELETE FROM sessions WHERE token = ?", (token,))
            self.conn.commit()
            self._cleanup_session_file()
            raise SessionExpiredError("Session expired. Run 'cdms login' again.")

        return self.user_repo.get_by_id(row["user_id"])

    def hash_password(self, password: str) -> str:
        return bcrypt.hashpw(
            password.encode(), bcrypt.gensalt(rounds=self.config.bcrypt_rounds)
        ).decode()

    def _read_session_token(self) -> str | None:
        if self.config.session_path.exists():
            return self.config.session_path.read_text().strip()
        return None

    def _cleanup_session_file(self) -> None:
        if self.config.session_path.exists():
            self.config.session_path.unlink()
