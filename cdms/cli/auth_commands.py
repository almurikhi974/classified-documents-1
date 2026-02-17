"""Authentication commands: login, logout, whoami."""

import click

from cdms.core.exceptions import AuthenticationError, CDMSError
from cdms.utils.decorators import require_auth
from cdms.utils.display import print_success, print_user


@click.group("auth", hidden=True)
def auth_group():
    """Authentication commands."""
    pass


@auth_group.command()
@click.option("--username", "-u", prompt="Username", help="Username")
@click.option("--password", "-p", prompt="Password", hide_input=True, help="Password")
@click.pass_context
def login(ctx, username, password):
    """Log in to CDMS."""
    try:
        auth = ctx.obj["auth"]
        user = auth.login(username, password)
        print_success(f"Welcome, {user.full_name or user.username}! "
                       f"[Role: {user.role.value}, Clearance: {user.clearance_level.short}]")
    except AuthenticationError as e:
        raise click.ClickException(str(e))


@auth_group.command()
@click.pass_context
def logout(ctx):
    """Log out of CDMS."""
    try:
        auth = ctx.obj["auth"]
        auth.logout()
        print_success("Logged out successfully.")
    except CDMSError as e:
        raise click.ClickException(str(e))


@auth_group.command()
@require_auth
@click.pass_context
def whoami(ctx):
    """Show the currently logged-in user."""
    user = ctx.obj["current_user"]
    print_user(user)
