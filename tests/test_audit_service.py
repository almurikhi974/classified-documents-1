"""Tests for audit_service."""

import pytest

from cdms.core.enums import AuditAction


class TestAuditService:
    def test_log_creates_entry(self, audit, admin_user):
        entry = audit.log(
            AuditAction.LOGIN,
            user=admin_user,
            resource="session",
            details={"ip": "127.0.0.1"},
        )
        assert entry.action == AuditAction.LOGIN
        assert entry.username == admin_user.username
        assert entry.details["ip"] == "127.0.0.1"

    def test_log_without_user(self, audit):
        entry = audit.log(
            AuditAction.LOGIN_FAILED,
            resource="username=unknown",
        )
        assert entry.user_id is None
        assert entry.username == ""

    def test_list_logs(self, audit, admin_user):
        audit.log(AuditAction.LOGIN, user=admin_user)
        audit.log(AuditAction.DOC_CREATE, user=admin_user, resource="doc:1")
        audit.log(AuditAction.LOGOUT, user=admin_user)

        logs = audit.list_logs(limit=10)
        assert len(logs) == 3

    def test_list_logs_filter_action(self, audit, admin_user):
        audit.log(AuditAction.LOGIN, user=admin_user)
        audit.log(AuditAction.DOC_CREATE, user=admin_user)

        logs = audit.list_logs(action=AuditAction.LOGIN)
        assert len(logs) == 1
        assert logs[0].action == AuditAction.LOGIN

    def test_list_logs_filter_username(self, audit, admin_user, analyst_user):
        audit.log(AuditAction.LOGIN, user=admin_user)
        audit.log(AuditAction.LOGIN, user=analyst_user)

        logs = audit.list_logs(username="testadmin")
        assert len(logs) == 1
        assert logs[0].username == "testadmin"

    def test_export_all(self, audit, admin_user):
        for i in range(5):
            audit.log(AuditAction.DOC_READ, user=admin_user, resource=f"doc:{i}")
        all_logs = audit.export_all()
        assert len(all_logs) == 5
