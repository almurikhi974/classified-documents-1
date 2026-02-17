"""Enumerations for classification levels, roles, and audit actions."""

from enum import Enum


class Classification(Enum):
    """Document classification levels with numeric ordering."""
    UNCLASSIFIED = 0
    CONFIDENTIAL = 1
    SECRET = 2
    TOP_SECRET = 3

    @classmethod
    def from_str(cls, value: str) -> "Classification":
        mapping = {
            "U": cls.UNCLASSIFIED,
            "C": cls.CONFIDENTIAL,
            "S": cls.SECRET,
            "TS": cls.TOP_SECRET,
        }
        upper = value.upper()
        if upper in mapping:
            return mapping[upper]
        for member in cls:
            if member.name == upper:
                return member
        raise ValueError(f"Invalid classification: {value}")

    @property
    def short(self) -> str:
        mapping = {
            self.UNCLASSIFIED: "U",
            self.CONFIDENTIAL: "C",
            self.SECRET: "S",
            self.TOP_SECRET: "TS",
        }
        return mapping[self]

    def __ge__(self, other):
        if not isinstance(other, Classification):
            return NotImplemented
        return self.value >= other.value

    def __gt__(self, other):
        if not isinstance(other, Classification):
            return NotImplemented
        return self.value > other.value

    def __le__(self, other):
        if not isinstance(other, Classification):
            return NotImplemented
        return self.value <= other.value

    def __lt__(self, other):
        if not isinstance(other, Classification):
            return NotImplemented
        return self.value < other.value


class Role(Enum):
    """User roles with permission levels."""
    VIEWER = "viewer"
    ANALYST = "analyst"
    ADMIN = "admin"

    @classmethod
    def from_str(cls, value: str) -> "Role":
        for member in cls:
            if member.value == value.lower():
                return member
        raise ValueError(f"Invalid role: {value}")


class AuditAction(Enum):
    """Audit log action types."""
    LOGIN = "login"
    LOGOUT = "logout"
    LOGIN_FAILED = "login_failed"
    USER_CREATE = "user_create"
    USER_UPDATE = "user_update"
    USER_DELETE = "user_delete"
    USER_PASSWD = "user_passwd"
    DOC_CREATE = "doc_create"
    DOC_READ = "doc_read"
    DOC_UPDATE = "doc_update"
    DOC_DELETE = "doc_delete"
    DOC_UPLOAD = "doc_upload"
    DOC_DOWNLOAD = "doc_download"
    DOC_SEARCH = "doc_search"
    DOC_TAG = "doc_tag"
    DOC_UNTAG = "doc_untag"
    TAG_CREATE = "tag_create"
    TAG_DELETE = "tag_delete"
    AUDIT_VIEW = "audit_view"
    AUDIT_EXPORT = "audit_export"
