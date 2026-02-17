"""AuditLog dataclass and repository."""

import json
from dataclasses import dataclass, field
from datetime import datetime
import sqlite3

from cdms.core.enums import AuditAction


@dataclass
class AuditLog:
    id: int
    user_id: int | None
    username: str
    action: AuditAction
    resource: str
    details: dict
    timestamp: datetime

    @classmethod
    def from_row(cls, row: sqlite3.Row) -> "AuditLog":
        return cls(
            id=row["id"],
            user_id=row["user_id"],
            username=row["username"],
            action=AuditAction(row["action"]),
            resource=row["resource"],
            details=json.loads(row["details"]) if row["details"] else {},
            timestamp=datetime.fromisoformat(row["timestamp"]),
        )


class AuditRepository:
    def __init__(self, conn: sqlite3.Connection):
        self.conn = conn

    def create(
        self,
        action: AuditAction,
        user_id: int | None = None,
        username: str = "",
        resource: str = "",
        details: dict | None = None,
    ) -> AuditLog:
        cursor = self.conn.execute(
            """INSERT INTO audit_logs (user_id, username, action, resource, details)
               VALUES (?, ?, ?, ?, ?)""",
            (
                user_id,
                username,
                action.value,
                resource,
                json.dumps(details or {}),
            ),
        )
        self.conn.commit()
        return self._get_by_id(cursor.lastrowid)

    def _get_by_id(self, log_id: int) -> AuditLog:
        row = self.conn.execute(
            "SELECT * FROM audit_logs WHERE id = ?", (log_id,)
        ).fetchone()
        return AuditLog.from_row(row)

    def list_logs(
        self,
        limit: int = 50,
        offset: int = 0,
        action: AuditAction | None = None,
        username: str | None = None,
    ) -> list[AuditLog]:
        query = "SELECT * FROM audit_logs WHERE 1=1"
        params: list = []
        if action:
            query += " AND action = ?"
            params.append(action.value)
        if username:
            query += " AND username = ? COLLATE NOCASE"
            params.append(username)
        query += " ORDER BY id DESC LIMIT ? OFFSET ?"
        params.extend([limit, offset])
        rows = self.conn.execute(query, params).fetchall()
        return [AuditLog.from_row(r) for r in rows]

    def export_all(self) -> list[AuditLog]:
        rows = self.conn.execute(
            "SELECT * FROM audit_logs ORDER BY id"
        ).fetchall()
        return [AuditLog.from_row(r) for r in rows]
