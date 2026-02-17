"""User management commands (admin only)."""

import click

from cdms.core.enums import Classification, Role
from cdms.core.exceptions import CDMSError
from cdms.models.user import UserRepository
from cdms.utils.decorators import require_auth, require_role
from cdms.utils.display import print_success, print_user, print_user_table
from cdms.utils.validators import (
    validate_classification,
    validate_email,
    validate_password,
    validate_role,
    validate_username,
)


@click.group("user")
def user_group():
    """User management (admin only)."""
    pass


@user_group.command("create")
@click.option("--username", "-u", prompt="Username", help="Username")
@click.option("--password", "-p", prompt="Password", hide_input=True, confirmation_prompt=True, help="Password")
@click.option("--role", "-r", prompt="Role (admin/analyst/viewer)", help="User role")
@click.option("--clearance", "-c", prompt="Clearance (U/C/S/TS)", help="Clearance level")
@click.option("--full-name", "-n", prompt="Full name", default="", help="Full name")
@click.option("--email", "-e", prompt="Email", default="", help="Email address")
@require_auth
@require_role(Role.ADMIN)
@click.pass_context
def create_user(ctx, username, password, role, clearance, full_name, email):
    """Create a new user."""
    try:
        username = validate_username(username)
        password = validate_password(password)
        role_enum = validate_role(role)
        cls_enum = validate_classification(clearance)
        email = validate_email(email)

        auth = ctx.obj["auth"]
        password_hash = auth.hash_password(password)
        user_repo = UserRepository(ctx.obj["conn"])
        user = user_repo.create(
            username=username,
            password_hash=password_hash,
            role=role_enum,
            clearance_level=cls_enum,
            full_name=full_name,
            email=email,
        )
        from cdms.core.enums import AuditAction
        ctx.obj["audit"].log(
            AuditAction.USER_CREATE,
            user=ctx.obj["current_user"],
            resource=f"user:{user.id}",
            details={"username": username, "role": role_enum.value},
        )
        print_success(f"User '{username}' created (ID: {user.id})")
    except CDMSError as e:
        raise click.ClickException(str(e))


@user_group.command("list")
@require_auth
@require_role(Role.ADMIN)
@click.option("--all", "show_all", is_flag=True, help="Include deactivated users")
@click.pass_context
def list_users(ctx, show_all):
    """List all users."""
    user_repo = UserRepository(ctx.obj["conn"])
    users = user_repo.list_all(include_inactive=show_all)
    if not users:
        click.echo("No users found.")
        return
    print_user_table(users)


@user_group.command("update")
@click.argument("user_id", type=int)
@click.option("--role", "-r", help="New role")
@click.option("--clearance", "-c", help="New clearance level")
@click.option("--full-name", "-n", help="New full name")
@click.option("--email", "-e", help="New email")
@require_auth
@require_role(Role.ADMIN)
@click.pass_context
def update_user(ctx, user_id, role, clearance, full_name, email):
    """Update a user's profile."""
    try:
        user_repo = UserRepository(ctx.obj["conn"])
        kwargs = {}
        if role:
            kwargs["role"] = validate_role(role)
        if clearance:
            kwargs["clearance_level"] = validate_classification(clearance)
        if full_name is not None:
            kwargs["full_name"] = full_name
        if email is not None:
            kwargs["email"] = validate_email(email)
        if not kwargs:
            raise click.ClickException("No fields to update")
        user = user_repo.update(user_id, **kwargs)
        from cdms.core.enums import AuditAction
        ctx.obj["audit"].log(
            AuditAction.USER_UPDATE,
            user=ctx.obj["current_user"],
            resource=f"user:{user_id}",
            details={"fields": list(kwargs.keys())},
        )
        print_success(f"User '{user.username}' updated")
        print_user(user)
    except CDMSError as e:
        raise click.ClickException(str(e))


@user_group.command("delete")
@click.argument("user_id", type=int)
@click.confirmation_option(prompt="Are you sure you want to deactivate this user?")
@require_auth
@require_role(Role.ADMIN)
@click.pass_context
def delete_user(ctx, user_id):
    """Deactivate a user."""
    try:
        user_repo = UserRepository(ctx.obj["conn"])
        target = user_repo.get_by_id(user_id)
        if target.id == ctx.obj["current_user"].id:
            raise click.ClickException("Cannot deactivate yourself")
        user_repo.deactivate(user_id)
        from cdms.core.enums import AuditAction
        ctx.obj["audit"].log(
            AuditAction.USER_DELETE,
            user=ctx.obj["current_user"],
            resource=f"user:{user_id}",
            details={"username": target.username},
        )
        print_success(f"User '{target.username}' deactivated")
    except CDMSError as e:
        raise click.ClickException(str(e))


@user_group.command("passwd")
@click.argument("user_id", type=int)
@click.option("--password", "-p", prompt="New password", hide_input=True, confirmation_prompt=True, help="New password")
@require_auth
@require_role(Role.ADMIN)
@click.pass_context
def change_password(ctx, user_id, password):
    """Change a user's password."""
    try:
        password = validate_password(password)
        auth = ctx.obj["auth"]
        password_hash = auth.hash_password(password)
        user_repo = UserRepository(ctx.obj["conn"])
        user = user_repo.update(user_id, password_hash=password_hash)
        from cdms.core.enums import AuditAction
        ctx.obj["audit"].log(
            AuditAction.USER_PASSWD,
            user=ctx.obj["current_user"],
            resource=f"user:{user_id}",
            details={"username": user.username},
        )
        print_success(f"Password changed for '{user.username}'")
    except CDMSError as e:
        raise click.ClickException(str(e))
