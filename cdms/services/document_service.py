"""Document business logic with clearance enforcement."""

import sqlite3
from pathlib import Path

from cdms.core.config import Config
from cdms.core.enums import AuditAction, Classification, Role
from cdms.core.exceptions import AuthorizationError, ClearanceError, NotFoundError
from cdms.models.document import Document, DocumentRepository
from cdms.models.tag import TagRepository
from cdms.models.user import User
from cdms.services.audit_service import AuditService
from cdms.services.crypto_service import CryptoService
from cdms.services.search_service import SearchService


class DocumentService:
    def __init__(
        self,
        conn: sqlite3.Connection,
        config: Config,
        audit: AuditService,
        crypto: CryptoService,
    ):
        self.conn = conn
        self.config = config
        self.doc_repo = DocumentRepository(conn)
        self.tag_repo = TagRepository(conn)
        self.audit = audit
        self.crypto = crypto
        self.search_service = SearchService(conn)

    def _check_clearance(self, user: User, classification: Classification) -> None:
        if user.clearance_level < classification:
            raise ClearanceError(
                f"Clearance {user.clearance_level.short} insufficient for "
                f"{classification.short} documents"
            )

    def _check_write_permission(self, user: User, doc: Document | None = None) -> None:
        if user.role == Role.VIEWER:
            raise AuthorizationError("Viewers cannot modify documents")
        if user.role == Role.ANALYST and doc and doc.author_id != user.id:
            raise AuthorizationError("Analysts can only modify their own documents")

    def create_document(
        self,
        user: User,
        title: str,
        classification: Classification,
        description: str = "",
        content: str = "",
    ) -> Document:
        if user.role == Role.VIEWER:
            raise AuthorizationError("Viewers cannot create documents")
        self._check_clearance(user, classification)
        doc = self.doc_repo.create(
            title=title,
            author_id=user.id,
            classification=classification,
            description=description,
            content=content,
        )
        self.audit.log(
            AuditAction.DOC_CREATE,
            user=user,
            resource=f"doc:{doc.id}",
            details={"title": title, "classification": classification.short},
        )
        return doc

    def read_document(self, user: User, doc_id: int) -> Document:
        doc = self.doc_repo.get_by_id(doc_id)
        self._check_clearance(user, doc.classification)
        self.audit.log(
            AuditAction.DOC_READ, user=user, resource=f"doc:{doc_id}"
        )
        return doc

    def update_document(self, user: User, doc_id: int, **kwargs) -> Document:
        doc = self.doc_repo.get_by_id(doc_id)
        self._check_clearance(user, doc.classification)
        self._check_write_permission(user, doc)
        if "classification" in kwargs:
            new_cls = kwargs["classification"]
            if isinstance(new_cls, str):
                new_cls = Classification.from_str(new_cls)
                kwargs["classification"] = new_cls
            self._check_clearance(user, new_cls)
        updated = self.doc_repo.update(doc_id, **kwargs)
        self.audit.log(
            AuditAction.DOC_UPDATE,
            user=user,
            resource=f"doc:{doc_id}",
            details={"fields": list(kwargs.keys())},
        )
        return updated

    def delete_document(self, user: User, doc_id: int) -> None:
        doc = self.doc_repo.get_by_id(doc_id)
        self._check_clearance(user, doc.classification)
        self._check_write_permission(user, doc)
        self.doc_repo.soft_delete(doc_id)
        self.audit.log(
            AuditAction.DOC_DELETE, user=user, resource=f"doc:{doc_id}"
        )

    def list_documents(
        self,
        user: User,
        author_id: int | None = None,
        tag_name: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> list[Document]:
        return self.doc_repo.list_documents(
            max_classification=user.clearance_level,
            author_id=author_id,
            tag_name=tag_name,
            limit=limit,
            offset=offset,
        )

    def search_documents(self, user: User, query: str, limit: int = 50) -> list[Document]:
        results = self.search_service.search(query, user.clearance_level, limit)
        self.audit.log(
            AuditAction.DOC_SEARCH,
            user=user,
            resource="search",
            details={"query": query, "results": len(results)},
        )
        return results

    def upload_file(self, user: User, doc_id: int, file_path: Path) -> Document:
        doc = self.doc_repo.get_by_id(doc_id)
        self._check_clearance(user, doc.classification)
        self._check_write_permission(user, doc)

        if not file_path.exists():
            raise NotFoundError(f"File not found: {file_path}")

        stored_name, file_size = self.crypto.encrypt_file(file_path)
        updated = self.doc_repo.update(
            doc_id,
            file_path=stored_name,
            original_filename=file_path.name,
            file_size=file_size,
        )
        self.audit.log(
            AuditAction.DOC_UPLOAD,
            user=user,
            resource=f"doc:{doc_id}",
            details={"filename": file_path.name, "size": file_size},
        )
        return updated

    def download_file(self, user: User, doc_id: int, output_dir: Path) -> Path:
        doc = self.doc_repo.get_by_id(doc_id)
        self._check_clearance(user, doc.classification)

        if not doc.file_path:
            raise NotFoundError(f"Document {doc_id} has no attached file")

        data = self.crypto.decrypt_file(doc.file_path)
        output_path = output_dir / (doc.original_filename or f"document_{doc_id}")
        output_path.write_bytes(data)
        self.audit.log(
            AuditAction.DOC_DOWNLOAD,
            user=user,
            resource=f"doc:{doc_id}",
            details={"filename": doc.original_filename},
        )
        return output_path

    def tag_document(self, user: User, doc_id: int, tag_name: str) -> None:
        doc = self.doc_repo.get_by_id(doc_id)
        self._check_clearance(user, doc.classification)
        self._check_write_permission(user, doc)
        tag = self.tag_repo.get_by_name(tag_name)
        self.tag_repo.add_tag_to_document(doc_id, tag.id)
        self.audit.log(
            AuditAction.DOC_TAG,
            user=user,
            resource=f"doc:{doc_id}",
            details={"tag": tag_name},
        )

    def untag_document(self, user: User, doc_id: int, tag_name: str) -> None:
        doc = self.doc_repo.get_by_id(doc_id)
        self._check_clearance(user, doc.classification)
        self._check_write_permission(user, doc)
        tag = self.tag_repo.get_by_name(tag_name)
        self.tag_repo.remove_tag_from_document(doc_id, tag.id)
        self.audit.log(
            AuditAction.DOC_UNTAG,
            user=user,
            resource=f"doc:{doc_id}",
            details={"tag": tag_name},
        )

    def get_document_tags(self, doc_id: int):
        return self.tag_repo.get_tags_for_document(doc_id)
