"""Tag dataclass and repository."""

from dataclasses import dataclass
import sqlite3

from cdms.core.exceptions import NotFoundError, DuplicateError


@dataclass
class Tag:
    id: int
    name: str

    @classmethod
    def from_row(cls, row: sqlite3.Row) -> "Tag":
        return cls(id=row["id"], name=row["name"])


class TagRepository:
    def __init__(self, conn: sqlite3.Connection):
        self.conn = conn

    def create(self, name: str) -> Tag:
        try:
            cursor = self.conn.execute("INSERT INTO tags (name) VALUES (?)", (name,))
            self.conn.commit()
            return self.get_by_id(cursor.lastrowid)
        except sqlite3.IntegrityError:
            raise DuplicateError(f"Tag '{name}' already exists")

    def get_by_id(self, tag_id: int) -> Tag:
        row = self.conn.execute("SELECT * FROM tags WHERE id = ?", (tag_id,)).fetchone()
        if row is None:
            raise NotFoundError(f"Tag with id {tag_id} not found")
        return Tag.from_row(row)

    def get_by_name(self, name: str) -> Tag:
        row = self.conn.execute(
            "SELECT * FROM tags WHERE name = ? COLLATE NOCASE", (name,)
        ).fetchone()
        if row is None:
            raise NotFoundError(f"Tag '{name}' not found")
        return Tag.from_row(row)

    def list_all(self) -> list[Tag]:
        rows = self.conn.execute("SELECT * FROM tags ORDER BY name").fetchall()
        return [Tag.from_row(r) for r in rows]

    def delete(self, tag_id: int) -> None:
        self.conn.execute("DELETE FROM document_tags WHERE tag_id = ?", (tag_id,))
        self.conn.execute("DELETE FROM tags WHERE id = ?", (tag_id,))
        self.conn.commit()

    def get_tags_for_document(self, document_id: int) -> list[Tag]:
        rows = self.conn.execute(
            """SELECT t.* FROM tags t
               JOIN document_tags dt ON t.id = dt.tag_id
               WHERE dt.document_id = ?
               ORDER BY t.name""",
            (document_id,),
        ).fetchall()
        return [Tag.from_row(r) for r in rows]

    def add_tag_to_document(self, document_id: int, tag_id: int) -> None:
        try:
            self.conn.execute(
                "INSERT INTO document_tags (document_id, tag_id) VALUES (?, ?)",
                (document_id, tag_id),
            )
            self.conn.commit()
        except sqlite3.IntegrityError:
            pass  # Already tagged

    def remove_tag_from_document(self, document_id: int, tag_id: int) -> None:
        self.conn.execute(
            "DELETE FROM document_tags WHERE document_id = ? AND tag_id = ?",
            (document_id, tag_id),
        )
        self.conn.commit()
