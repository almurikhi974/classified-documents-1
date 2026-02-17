"""Full-text search service using FTS5."""

import sqlite3

from cdms.core.enums import Classification
from cdms.models.document import Document, DocumentRepository


class SearchService:
    def __init__(self, conn: sqlite3.Connection):
        self.doc_repo = DocumentRepository(conn)

    def search(
        self,
        query: str,
        max_classification: Classification | None = None,
        limit: int = 50,
    ) -> list[Document]:
        """Search documents using FTS5 with clearance filtering."""
        # Sanitize query for FTS5 - wrap terms in quotes for safety
        terms = query.strip().split()
        if not terms:
            return []
        fts_query = " ".join(f'"{t}"' for t in terms)
        return self.doc_repo.search_fts(fts_query, max_classification, limit)
