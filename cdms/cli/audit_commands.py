"""Audit log commands (admin only)."""

import csv
import io
import json

import click

from cdms.core.enums import AuditAction, Role
from cdms.core.exceptions import CDMSError
from cdms.utils.decorators import require_auth, require_role
from cdms.utils.display import print_audit_table, print_success


@click.group("audit")
def audit_group():
    """Audit log operations (admin only)."""
    pass


@audit_group.command("view")
@click.option("--limit", "-l", default=50, help="Max records")
@click.option("--offset", "-o", default=0, help="Offset")
@click.option("--action", "-a", help="Filter by action type")
@click.option("--user", "-u", "username", help="Filter by username")
@require_auth
@require_role(Role.ADMIN)
@click.pass_context
def view_audit(ctx, limit, offset, action, username):
    """View audit logs."""
    try:
        audit = ctx.obj["audit"]
        current_user = ctx.obj["current_user"]

        action_enum = None
        if action:
            try:
                action_enum = AuditAction(action)
            except ValueError:
                raise click.ClickException(f"Invalid action: {action}")

        # Log the audit view itself
        audit.log(
            AuditAction.AUDIT_VIEW,
            user=current_user,
            resource="audit_logs",
        )

        logs = audit.list_logs(
            limit=limit, offset=offset, action=action_enum, username=username
        )
        if not logs:
            click.echo("No audit logs found.")
            return
        print_audit_table(logs)
    except CDMSError as e:
        raise click.ClickException(str(e))


@audit_group.command("export")
@click.option("--format", "-f", "fmt", type=click.Choice(["json", "csv"]), default="json", help="Export format")
@click.option("--output", "-o", "output_file", default=None, help="Output file path")
@require_auth
@require_role(Role.ADMIN)
@click.pass_context
def export_audit(ctx, fmt, output_file):
    """Export all audit logs."""
    try:
        audit = ctx.obj["audit"]
        current_user = ctx.obj["current_user"]

        audit.log(
            AuditAction.AUDIT_EXPORT,
            user=current_user,
            resource="audit_logs",
            details={"format": fmt},
        )

        logs = audit.export_all()
        if not logs:
            click.echo("No audit logs to export.")
            return

        if fmt == "json":
            data = json.dumps(
                [
                    {
                        "id": log.id,
                        "user_id": log.user_id,
                        "username": log.username,
                        "action": log.action.value,
                        "resource": log.resource,
                        "details": log.details,
                        "timestamp": log.timestamp.isoformat(),
                    }
                    for log in logs
                ],
                indent=2,
            )
        else:
            buf = io.StringIO()
            writer = csv.writer(buf)
            writer.writerow(["id", "user_id", "username", "action", "resource", "details", "timestamp"])
            for log in logs:
                writer.writerow([
                    log.id, log.user_id, log.username, log.action.value,
                    log.resource, json.dumps(log.details), log.timestamp.isoformat(),
                ])
            data = buf.getvalue()

        if output_file:
            with open(output_file, "w") as f:
                f.write(data)
            print_success(f"Audit logs exported to {output_file}")
        else:
            click.echo(data)
    except CDMSError as e:
        raise click.ClickException(str(e))
