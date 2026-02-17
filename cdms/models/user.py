"""User dataclass and repository."""

from dataclasses import dataclass
from datetime import datetime
import sqlite3

from cdms.core.enums import Classification, Role
from cdms.core.exceptions import NotFoundError, DuplicateError


@dataclass
class User:
    id: int
    username: str
    password_hash: str
    role: Role
    clearance_level: Classification
    full_name: str
    email: str
    is_active: bool
    created_at: datetime
    updated_at: datetime

    @classmethod
    def from_row(cls, row: sqlite3.Row) -> "User":
        return cls(
            id=row["id"],
            username=row["username"],
            password_hash=row["password_hash"],
            role=Role.from_str(row["role"]),
            clearance_level=Classification.from_str(row["clearance_level"]),
            full_name=row["full_name"],
            email=row["email"],
            is_active=bool(row["is_active"]),
            created_at=datetime.fromisoformat(row["created_at"]),
            updated_at=datetime.fromisoformat(row["updated_at"]),
        )


class UserRepository:
    def __init__(self, conn: sqlite3.Connection):
        self.conn = conn

    def create(
        self,
        username: str,
        password_hash: str,
        role: Role,
        clearance_level: Classification,
        full_name: str = "",
        email: str = "",
    ) -> User:
        try:
            cursor = self.conn.execute(
                """INSERT INTO users (username, password_hash, role, clearance_level, full_name, email)
                   VALUES (?, ?, ?, ?, ?, ?)""",
                (username, password_hash, role.value, clearance_level.short, full_name, email),
            )
            self.conn.commit()
            return self.get_by_id(cursor.lastrowid)
        except sqlite3.IntegrityError:
            raise DuplicateError(f"Username '{username}' already exists")

    def get_by_id(self, user_id: int) -> User:
        row = self.conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
        if row is None:
            raise NotFoundError(f"User with id {user_id} not found")
        return User.from_row(row)

    def get_by_username(self, username: str) -> User:
        row = self.conn.execute(
            "SELECT * FROM users WHERE username = ? COLLATE NOCASE", (username,)
        ).fetchone()
        if row is None:
            raise NotFoundError(f"User '{username}' not found")
        return User.from_row(row)

    def list_all(self, include_inactive: bool = False) -> list[User]:
        if include_inactive:
            rows = self.conn.execute("SELECT * FROM users ORDER BY id").fetchall()
        else:
            rows = self.conn.execute(
                "SELECT * FROM users WHERE is_active = 1 ORDER BY id"
            ).fetchall()
        return [User.from_row(r) for r in rows]

    def update(self, user_id: int, **kwargs) -> User:
        allowed = {"role", "clearance_level", "full_name", "email", "is_active", "password_hash"}
        updates = {}
        for key, value in kwargs.items():
            if key not in allowed:
                continue
            if key == "role" and isinstance(value, Role):
                value = value.value
            elif key == "clearance_level" and isinstance(value, Classification):
                value = value.short
            updates[key] = value

        if not updates:
            return self.get_by_id(user_id)

        set_clause = ", ".join(f"{k} = ?" for k in updates)
        values = list(updates.values()) + [user_id]
        self.conn.execute(
            f"UPDATE users SET {set_clause}, updated_at = datetime('now') WHERE id = ?",
            values,
        )
        self.conn.commit()
        return self.get_by_id(user_id)

    def deactivate(self, user_id: int) -> None:
        self.conn.execute(
            "UPDATE users SET is_active = 0, updated_at = datetime('now') WHERE id = ?",
            (user_id,),
        )
        self.conn.commit()
