"""Audit logging service."""

import sqlite3

from cdms.core.enums import AuditAction
from cdms.models.audit import AuditLog, AuditRepository
from cdms.models.user import User


class AuditService:
    def __init__(self, conn: sqlite3.Connection):
        self.repo = AuditRepository(conn)

    def log(
        self,
        action: AuditAction,
        user: User | None = None,
        resource: str = "",
        details: dict | None = None,
    ) -> AuditLog:
        return self.repo.create(
            action=action,
            user_id=user.id if user else None,
            username=user.username if user else "",
            resource=resource,
            details=details,
        )

    def list_logs(
        self,
        limit: int = 50,
        offset: int = 0,
        action: AuditAction | None = None,
        username: str | None = None,
    ) -> list[AuditLog]:
        return self.repo.list_logs(
            limit=limit, offset=offset, action=action, username=username
        )

    def export_all(self) -> list[AuditLog]:
        return self.repo.export_all()
