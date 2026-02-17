"""Tests for document_service."""

import pytest

from cdms.core.enums import Classification
from cdms.core.exceptions import AuthorizationError, ClearanceError, NotFoundError


class TestCreateDocument:
    def test_create_success(self, doc_service, admin_user):
        doc = doc_service.create_document(
            admin_user, "Test Doc", Classification.SECRET, "desc", "content"
        )
        assert doc.title == "Test Doc"
        assert doc.classification == Classification.SECRET
        assert doc.author_id == admin_user.id

    def test_viewer_cannot_create(self, doc_service, viewer_user):
        with pytest.raises(AuthorizationError):
            doc_service.create_document(
                viewer_user, "Test", Classification.UNCLASSIFIED
            )

    def test_clearance_enforced(self, doc_service, analyst_user):
        # analyst has S clearance, can't create TS
        with pytest.raises(ClearanceError):
            doc_service.create_document(
                analyst_user, "Top Secret", Classification.TOP_SECRET
            )


class TestReadDocument:
    def test_read_success(self, doc_service, admin_user):
        doc = doc_service.create_document(
            admin_user, "Readable", Classification.CONFIDENTIAL
        )
        result = doc_service.read_document(admin_user, doc.id)
        assert result.id == doc.id

    def test_clearance_blocks_read(self, doc_service, admin_user, viewer_user):
        doc = doc_service.create_document(
            admin_user, "Secret Doc", Classification.SECRET
        )
        with pytest.raises(ClearanceError):
            doc_service.read_document(viewer_user, doc.id)

    def test_read_nonexistent(self, doc_service, admin_user):
        with pytest.raises(NotFoundError):
            doc_service.read_document(admin_user, 9999)


class TestUpdateDocument:
    def test_admin_can_update_any(self, doc_service, admin_user, analyst_user):
        doc = doc_service.create_document(
            analyst_user, "Analyst Doc", Classification.SECRET
        )
        updated = doc_service.update_document(
            admin_user, doc.id, title="Updated Title"
        )
        assert updated.title == "Updated Title"

    def test_analyst_can_update_own(self, doc_service, analyst_user):
        doc = doc_service.create_document(
            analyst_user, "My Doc", Classification.CONFIDENTIAL
        )
        updated = doc_service.update_document(
            analyst_user, doc.id, description="new desc"
        )
        assert updated.description == "new desc"

    def test_analyst_cannot_update_others(self, doc_service, admin_user, analyst_user):
        doc = doc_service.create_document(
            admin_user, "Admin Doc", Classification.CONFIDENTIAL
        )
        with pytest.raises(AuthorizationError):
            doc_service.update_document(analyst_user, doc.id, title="Hacked")


class TestDeleteDocument:
    def test_delete_success(self, doc_service, admin_user):
        doc = doc_service.create_document(
            admin_user, "To Delete", Classification.UNCLASSIFIED
        )
        doc_service.delete_document(admin_user, doc.id)
        with pytest.raises(NotFoundError):
            doc_service.read_document(admin_user, doc.id)


class TestListAndSearch:
    def test_list_respects_clearance(self, doc_service, admin_user, viewer_user):
        doc_service.create_document(admin_user, "Public", Classification.UNCLASSIFIED)
        doc_service.create_document(admin_user, "Secret", Classification.SECRET)
        docs = doc_service.list_documents(viewer_user)
        # viewer has C clearance, should see U and C only
        assert all(d.classification <= Classification.CONFIDENTIAL for d in docs)

    def test_search(self, doc_service, admin_user):
        doc_service.create_document(
            admin_user, "Alpha Report", Classification.UNCLASSIFIED,
            content="The alpha project is progressing well"
        )
        doc_service.create_document(
            admin_user, "Beta Report", Classification.UNCLASSIFIED,
            content="Beta testing is underway"
        )
        results = doc_service.search_documents(admin_user, "alpha")
        assert len(results) >= 1
        assert any("Alpha" in d.title for d in results)
