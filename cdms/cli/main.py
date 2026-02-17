"""Root CLI group, init command, and service factory."""

import click

from cdms.core.config import Config
from cdms.core.database import get_connection, initialize_database
from cdms.services.audit_service import AuditService
from cdms.services.auth_service import AuthService
from cdms.services.crypto_service import CryptoService
from cdms.services.document_service import DocumentService


def _build_services(config: Config) -> dict:
    """Build all service instances with shared connection."""
    conn = get_connection(config)
    audit = AuditService(conn)
    crypto = CryptoService(config)
    auth = AuthService(conn, config, audit)
    doc_service = DocumentService(conn, config, audit, crypto)
    return {
        "config": config,
        "conn": conn,
        "audit": audit,
        "auth": auth,
        "crypto": crypto,
        "doc_service": doc_service,
    }


@click.group()
@click.pass_context
def cli(ctx):
    """Classified Documents Management System (CDMS)."""
    ctx.ensure_object(dict)
    config = Config()
    ctx.obj["config"] = config
    # Lazy-build services only if DB exists (init creates it)
    if config.db_path.exists():
        ctx.obj.update(_build_services(config))


@cli.command()
@click.pass_context
def init(ctx):
    """Initialize the database and seed the default admin user."""
    config = ctx.obj["config"]
    initialize_database(config)
    click.echo("Database initialized successfully.")
    click.echo(f"Default admin account: {config.default_admin_username} / {config.default_admin_password}")
    click.echo("Please change the admin password after first login.")


# Register sub-groups
from cdms.cli.auth_commands import auth_group  # noqa: E402
from cdms.cli.user_commands import user_group  # noqa: E402
from cdms.cli.doc_commands import doc_group  # noqa: E402
from cdms.cli.audit_commands import audit_group  # noqa: E402
from cdms.cli.tag_commands import tag_group  # noqa: E402

cli.add_command(auth_group)
cli.add_command(user_group)
cli.add_command(doc_group)
cli.add_command(audit_group)
cli.add_command(tag_group)

# Promote auth commands (login, logout, whoami) to top level
for cmd_name in ("login", "logout", "whoami"):
    cmd = auth_group.get_command(None, cmd_name)
    if cmd:
        cli.add_command(cmd, cmd_name)


@cli.command()
@click.option("--host", default="0.0.0.0", help="Host to bind to.")
@click.option("--port", default=5000, type=int, help="Port to bind to.")
@click.option("--no-browser", is_flag=True, help="Don't open browser automatically.")
@click.option("--debug", is_flag=True, help="Run in debug mode.")
@click.pass_context
def serve(ctx, host, port, no_browser, debug):
    """Start the CDMS web interface."""
    from cdms.web.app import create_app

    config = ctx.obj["config"]
    if not config.db_path.exists():
        initialize_database(config)
        click.echo("Database initialized (first run).")

    app = create_app(config)
    url = f"http://{host}:{port}"
    click.echo(f"Starting CDMS web interface at {url}")

    if not no_browser:
        import webbrowser
        import threading
        threading.Timer(1.0, webbrowser.open, args=[url]).start()

    app.run(host=host, port=port, debug=debug)
