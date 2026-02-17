"""Document dataclass and repository."""

from dataclasses import dataclass
from datetime import datetime
import sqlite3

from cdms.core.enums import Classification
from cdms.core.exceptions import NotFoundError


@dataclass
class Document:
    id: int
    title: str
    description: str
    classification: Classification
    content: str
    file_path: str | None
    original_filename: str | None
    file_size: int | None
    author_id: int
    created_at: datetime
    updated_at: datetime
    is_deleted: bool

    @classmethod
    def from_row(cls, row: sqlite3.Row) -> "Document":
        return cls(
            id=row["id"],
            title=row["title"],
            description=row["description"],
            classification=Classification.from_str(row["classification"]),
            content=row["content"],
            file_path=row["file_path"],
            original_filename=row["original_filename"],
            file_size=row["file_size"],
            author_id=row["author_id"],
            created_at=datetime.fromisoformat(row["created_at"]),
            updated_at=datetime.fromisoformat(row["updated_at"]),
            is_deleted=bool(row["is_deleted"]),
        )


class DocumentRepository:
    def __init__(self, conn: sqlite3.Connection):
        self.conn = conn

    def create(
        self,
        title: str,
        author_id: int,
        classification: Classification,
        description: str = "",
        content: str = "",
    ) -> Document:
        cursor = self.conn.execute(
            """INSERT INTO documents (title, description, classification, content, author_id)
               VALUES (?, ?, ?, ?, ?)""",
            (title, description, classification.short, content, author_id),
        )
        self.conn.commit()
        return self.get_by_id(cursor.lastrowid)

    def get_by_id(self, doc_id: int) -> Document:
        row = self.conn.execute(
            "SELECT * FROM documents WHERE id = ? AND is_deleted = 0", (doc_id,)
        ).fetchone()
        if row is None:
            raise NotFoundError(f"Document with id {doc_id} not found")
        return Document.from_row(row)

    def list_documents(
        self,
        max_classification: Classification | None = None,
        author_id: int | None = None,
        tag_name: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> list[Document]:
        query = "SELECT d.* FROM documents d WHERE d.is_deleted = 0"
        params: list = []

        if max_classification is not None:
            levels = [c.short for c in Classification if c <= max_classification]
            placeholders = ",".join("?" for _ in levels)
            query += f" AND d.classification IN ({placeholders})"
            params.extend(levels)

        if author_id is not None:
            query += " AND d.author_id = ?"
            params.append(author_id)

        if tag_name is not None:
            query += """ AND d.id IN (
                SELECT dt.document_id FROM document_tags dt
                JOIN tags t ON t.id = dt.tag_id
                WHERE t.name = ? COLLATE NOCASE
            )"""
            params.append(tag_name)

        query += " ORDER BY d.updated_at DESC LIMIT ? OFFSET ?"
        params.extend([limit, offset])

        rows = self.conn.execute(query, params).fetchall()
        return [Document.from_row(r) for r in rows]

    def update(self, doc_id: int, **kwargs) -> Document:
        allowed = {"title", "description", "classification", "content", "file_path", "original_filename", "file_size"}
        updates = {}
        for key, value in kwargs.items():
            if key not in allowed:
                continue
            if key == "classification" and isinstance(value, Classification):
                value = value.short
            updates[key] = value

        if not updates:
            return self.get_by_id(doc_id)

        set_clause = ", ".join(f"{k} = ?" for k in updates)
        values = list(updates.values()) + [doc_id]
        self.conn.execute(
            f"UPDATE documents SET {set_clause}, updated_at = datetime('now') WHERE id = ? AND is_deleted = 0",
            values,
        )
        self.conn.commit()
        return self.get_by_id(doc_id)

    def soft_delete(self, doc_id: int) -> None:
        self.conn.execute(
            "UPDATE documents SET is_deleted = 1, updated_at = datetime('now') WHERE id = ?",
            (doc_id,),
        )
        self.conn.commit()

    def search_fts(
        self,
        query: str,
        max_classification: Classification | None = None,
        limit: int = 50,
    ) -> list[Document]:
        sql = """SELECT d.* FROM documents d
                 JOIN documents_fts fts ON d.id = fts.rowid
                 WHERE documents_fts MATCH ? AND d.is_deleted = 0"""
        params: list = [query]

        if max_classification is not None:
            levels = [c.short for c in Classification if c <= max_classification]
            placeholders = ",".join("?" for _ in levels)
            sql += f" AND d.classification IN ({placeholders})"
            params.extend(levels)

        sql += " ORDER BY rank LIMIT ?"
        params.append(limit)

        rows = self.conn.execute(sql, params).fetchall()
        return [Document.from_row(r) for r in rows]
