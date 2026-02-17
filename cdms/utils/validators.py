"""Input validation helpers."""

import re

from cdms.core.enums import Classification, Role
from cdms.core.exceptions import ValidationError


def validate_username(username: str) -> str:
    username = username.strip()
    if not username:
        raise ValidationError("Username cannot be empty")
    if len(username) < 3:
        raise ValidationError("Username must be at least 3 characters")
    if len(username) > 50:
        raise ValidationError("Username must be at most 50 characters")
    if not re.match(r'^[a-zA-Z0-9_.-]+$', username):
        raise ValidationError("Username can only contain letters, digits, '_', '.', '-'")
    return username


def validate_password(password: str) -> str:
    if len(password) < 8:
        raise ValidationError("Password must be at least 8 characters")
    return password


def validate_classification(value: str) -> Classification:
    try:
        return Classification.from_str(value)
    except ValueError:
        raise ValidationError(f"Invalid classification '{value}'. Use: U, C, S, TS")


def validate_role(value: str) -> Role:
    try:
        return Role.from_str(value)
    except ValueError:
        raise ValidationError(f"Invalid role '{value}'. Use: admin, analyst, viewer")


def validate_email(email: str) -> str:
    email = email.strip()
    if email and not re.match(r'^[^@]+@[^@]+\.[^@]+$', email):
        raise ValidationError(f"Invalid email: {email}")
    return email
