"""Custom exception hierarchy."""


class CDMSError(Exception):
    """Base exception for CDMS."""


class AuthenticationError(CDMSError):
    """Raised when authentication fails."""


class AuthorizationError(CDMSError):
    """Raised when user lacks required permissions."""


class ClearanceError(CDMSError):
    """Raised when user clearance is insufficient."""


class NotFoundError(CDMSError):
    """Raised when a resource is not found."""


class ValidationError(CDMSError):
    """Raised for invalid input."""


class DuplicateError(CDMSError):
    """Raised when a unique constraint is violated."""


class SessionExpiredError(AuthenticationError):
    """Raised when a session has expired."""
