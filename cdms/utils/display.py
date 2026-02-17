"""Rich formatting helpers for terminal output."""

from rich.console import Console
from rich.panel import Panel
from rich.table import Table
from rich.text import Text

from cdms.core.enums import Classification, Role
from cdms.models.audit import AuditLog
from cdms.models.document import Document
from cdms.models.tag import Tag
from cdms.models.user import User

console = Console()

CLASSIFICATION_STYLES = {
    Classification.UNCLASSIFIED: "green",
    Classification.CONFIDENTIAL: "blue",
    Classification.SECRET: "yellow",
    Classification.TOP_SECRET: "bold red",
}


def classification_badge(cls: Classification) -> Text:
    style = CLASSIFICATION_STYLES.get(cls, "white")
    return Text(f"[{cls.short}]", style=style)


def print_success(message: str) -> None:
    console.print(f"[green]{message}[/green]")


def print_error(message: str) -> None:
    console.print(f"[bold red]Error:[/bold red] {message}")


def print_warning(message: str) -> None:
    console.print(f"[yellow]Warning:[/yellow] {message}")


def print_user(user: User) -> None:
    table = Table(show_header=False, box=None, padding=(0, 2))
    table.add_column("Field", style="bold")
    table.add_column("Value")
    table.add_row("ID", str(user.id))
    table.add_row("Username", user.username)
    table.add_row("Full Name", user.full_name)
    table.add_row("Email", user.email)
    table.add_row("Role", user.role.value)
    table.add_row("Clearance", user.clearance_level.short)
    table.add_row("Active", "Yes" if user.is_active else "No")
    table.add_row("Created", user.created_at.strftime("%Y-%m-%d %H:%M"))
    console.print(Panel(table, title=f"User: {user.username}"))


def print_user_table(users: list[User]) -> None:
    table = Table(title="Users")
    table.add_column("ID", style="dim")
    table.add_column("Username")
    table.add_column("Full Name")
    table.add_column("Role")
    table.add_column("Clearance")
    table.add_column("Active")
    for u in users:
        style = CLASSIFICATION_STYLES.get(u.clearance_level, "white")
        table.add_row(
            str(u.id),
            u.username,
            u.full_name,
            u.role.value,
            Text(u.clearance_level.short, style=style),
            "Yes" if u.is_active else "No",
        )
    console.print(table)


def print_document(doc: Document, tags: list[Tag] | None = None) -> None:
    table = Table(show_header=False, box=None, padding=(0, 2))
    table.add_column("Field", style="bold")
    table.add_column("Value")
    table.add_row("ID", str(doc.id))
    table.add_row("Title", doc.title)
    cls_style = CLASSIFICATION_STYLES.get(doc.classification, "white")
    table.add_row("Classification", Text(doc.classification.short, style=cls_style))
    table.add_row("Description", doc.description or "(none)")
    table.add_row("Content", (doc.content[:200] + "...") if len(doc.content) > 200 else (doc.content or "(none)"))
    table.add_row("Author ID", str(doc.author_id))
    if doc.original_filename:
        table.add_row("File", f"{doc.original_filename} ({doc.file_size or 0} bytes)")
    if tags:
        table.add_row("Tags", ", ".join(t.name for t in tags))
    table.add_row("Created", doc.created_at.strftime("%Y-%m-%d %H:%M"))
    table.add_row("Updated", doc.updated_at.strftime("%Y-%m-%d %H:%M"))
    console.print(Panel(table, title=f"Document #{doc.id}"))


def print_document_table(docs: list[Document]) -> None:
    table = Table(title="Documents")
    table.add_column("ID", style="dim")
    table.add_column("Title")
    table.add_column("Class.")
    table.add_column("Author")
    table.add_column("File")
    table.add_column("Updated")
    for d in docs:
        cls_style = CLASSIFICATION_STYLES.get(d.classification, "white")
        table.add_row(
            str(d.id),
            d.title,
            Text(d.classification.short, style=cls_style),
            str(d.author_id),
            d.original_filename or "-",
            d.updated_at.strftime("%Y-%m-%d %H:%M"),
        )
    console.print(table)


def print_audit_table(logs: list[AuditLog]) -> None:
    table = Table(title="Audit Logs")
    table.add_column("ID", style="dim")
    table.add_column("Timestamp")
    table.add_column("User")
    table.add_column("Action")
    table.add_column("Resource")
    table.add_column("Details")
    for log in logs:
        table.add_row(
            str(log.id),
            log.timestamp.strftime("%Y-%m-%d %H:%M:%S"),
            log.username,
            log.action.value,
            log.resource,
            str(log.details) if log.details else "",
        )
    console.print(table)


def print_tag_table(tags: list[Tag]) -> None:
    table = Table(title="Tags")
    table.add_column("ID", style="dim")
    table.add_column("Name")
    for t in tags:
        table.add_row(str(t.id), t.name)
    console.print(table)
