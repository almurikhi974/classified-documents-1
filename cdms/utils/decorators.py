"""CLI decorators for authentication and role enforcement."""

import functools

import click

from cdms.core.enums import Role
from cdms.core.exceptions import AuthenticationError, AuthorizationError, CDMSError


def require_auth(f):
    """Decorator that injects the current user into the Click context."""
    @functools.wraps(f)
    def wrapper(*args, **kwargs):
        ctx = click.get_current_context()
        services = ctx.obj
        try:
            user = services["auth"].get_current_user()
        except AuthenticationError as e:
            raise click.ClickException(str(e))
        ctx.obj["current_user"] = user
        return f(*args, **kwargs)
    return wrapper


def require_role(*roles: Role):
    """Decorator that checks the current user's role."""
    def decorator(f):
        @functools.wraps(f)
        def wrapper(*args, **kwargs):
            ctx = click.get_current_context()
            user = ctx.obj.get("current_user")
            if user is None:
                raise click.ClickException("Authentication required")
            if user.role not in roles:
                raise click.ClickException(
                    f"Permission denied. Required role: {', '.join(r.value for r in roles)}"
                )
            return f(*args, **kwargs)
        return wrapper
    return decorator
