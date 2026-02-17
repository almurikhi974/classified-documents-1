"""Document operation commands."""

from pathlib import Path

import click

from cdms.core.enums import Classification, Role
from cdms.core.exceptions import CDMSError
from cdms.utils.decorators import require_auth, require_role
from cdms.utils.display import print_document, print_document_table, print_success
from cdms.utils.validators import validate_classification


@click.group("doc")
def doc_group():
    """Document operations."""
    pass


@doc_group.command("create")
@click.option("--title", "-t", prompt="Title", help="Document title")
@click.option("--classification", "-c", prompt="Classification (U/C/S/TS)", help="Classification level")
@click.option("--description", "-d", default="", help="Description")
@click.option("--content", default="", help="Document content")
@require_auth
@require_role(Role.ADMIN, Role.ANALYST)
@click.pass_context
def create_doc(ctx, title, classification, description, content):
    """Create a new document."""
    try:
        cls_enum = validate_classification(classification)
        doc_svc = ctx.obj["doc_service"]
        user = ctx.obj["current_user"]
        doc = doc_svc.create_document(user, title, cls_enum, description, content)
        print_success(f"Document created (ID: {doc.id})")
        print_document(doc)
    except CDMSError as e:
        raise click.ClickException(str(e))


@doc_group.command("read")
@click.argument("doc_id", type=int)
@require_auth
@click.pass_context
def read_doc(ctx, doc_id):
    """Read a document."""
    try:
        doc_svc = ctx.obj["doc_service"]
        user = ctx.obj["current_user"]
        doc = doc_svc.read_document(user, doc_id)
        tags = doc_svc.get_document_tags(doc_id)
        print_document(doc, tags)
    except CDMSError as e:
        raise click.ClickException(str(e))


@doc_group.command("update")
@click.argument("doc_id", type=int)
@click.option("--title", "-t", help="New title")
@click.option("--classification", "-c", help="New classification")
@click.option("--description", "-d", help="New description")
@click.option("--content", help="New content")
@require_auth
@require_role(Role.ADMIN, Role.ANALYST)
@click.pass_context
def update_doc(ctx, doc_id, title, classification, description, content):
    """Update a document."""
    try:
        doc_svc = ctx.obj["doc_service"]
        user = ctx.obj["current_user"]
        kwargs = {}
        if title is not None:
            kwargs["title"] = title
        if classification is not None:
            kwargs["classification"] = validate_classification(classification)
        if description is not None:
            kwargs["description"] = description
        if content is not None:
            kwargs["content"] = content
        if not kwargs:
            raise click.ClickException("No fields to update")
        doc = doc_svc.update_document(user, doc_id, **kwargs)
        print_success(f"Document #{doc_id} updated")
        print_document(doc)
    except CDMSError as e:
        raise click.ClickException(str(e))


@doc_group.command("delete")
@click.argument("doc_id", type=int)
@click.confirmation_option(prompt="Are you sure you want to delete this document?")
@require_auth
@require_role(Role.ADMIN, Role.ANALYST)
@click.pass_context
def delete_doc(ctx, doc_id):
    """Delete a document (soft delete)."""
    try:
        doc_svc = ctx.obj["doc_service"]
        user = ctx.obj["current_user"]
        doc_svc.delete_document(user, doc_id)
        print_success(f"Document #{doc_id} deleted")
    except CDMSError as e:
        raise click.ClickException(str(e))


@doc_group.command("list")
@click.option("--tag", "-t", help="Filter by tag name")
@click.option("--mine", is_flag=True, help="Show only my documents")
@click.option("--limit", "-l", default=50, help="Max results")
@click.option("--offset", "-o", default=0, help="Offset")
@require_auth
@click.pass_context
def list_docs(ctx, tag, mine, limit, offset):
    """List documents."""
    try:
        doc_svc = ctx.obj["doc_service"]
        user = ctx.obj["current_user"]
        author_id = user.id if mine else None
        docs = doc_svc.list_documents(user, author_id=author_id, tag_name=tag, limit=limit, offset=offset)
        if not docs:
            click.echo("No documents found.")
            return
        print_document_table(docs)
    except CDMSError as e:
        raise click.ClickException(str(e))


@doc_group.command("search")
@click.argument("query")
@click.option("--limit", "-l", default=50, help="Max results")
@require_auth
@click.pass_context
def search_docs(ctx, query, limit):
    """Full-text search documents."""
    try:
        doc_svc = ctx.obj["doc_service"]
        user = ctx.obj["current_user"]
        docs = doc_svc.search_documents(user, query, limit)
        if not docs:
            click.echo("No matching documents found.")
            return
        print_document_table(docs)
    except CDMSError as e:
        raise click.ClickException(str(e))


@doc_group.command("upload")
@click.argument("doc_id", type=int)
@click.argument("file_path", type=click.Path(exists=True))
@require_auth
@require_role(Role.ADMIN, Role.ANALYST)
@click.pass_context
def upload_file(ctx, doc_id, file_path):
    """Upload and encrypt a file attachment to a document."""
    try:
        doc_svc = ctx.obj["doc_service"]
        user = ctx.obj["current_user"]
        doc = doc_svc.upload_file(user, doc_id, Path(file_path))
        print_success(f"File uploaded to document #{doc_id} ({doc.original_filename}, {doc.file_size} bytes)")
    except CDMSError as e:
        raise click.ClickException(str(e))


@doc_group.command("download")
@click.argument("doc_id", type=int)
@click.option("--output-dir", "-o", default=".", type=click.Path(), help="Output directory")
@require_auth
@click.pass_context
def download_file(ctx, doc_id, output_dir):
    """Download and decrypt a document's file attachment."""
    try:
        doc_svc = ctx.obj["doc_service"]
        user = ctx.obj["current_user"]
        output_path = doc_svc.download_file(user, doc_id, Path(output_dir))
        print_success(f"File downloaded to: {output_path}")
    except CDMSError as e:
        raise click.ClickException(str(e))


@doc_group.command("tag")
@click.argument("doc_id", type=int)
@click.option("--add", "-a", "add_tag", help="Tag name to add")
@click.option("--remove", "-r", "remove_tag", help="Tag name to remove")
@require_auth
@require_role(Role.ADMIN, Role.ANALYST)
@click.pass_context
def manage_doc_tags(ctx, doc_id, add_tag, remove_tag):
    """Add or remove tags on a document."""
    try:
        doc_svc = ctx.obj["doc_service"]
        user = ctx.obj["current_user"]
        if add_tag:
            doc_svc.tag_document(user, doc_id, add_tag)
            print_success(f"Tag '{add_tag}' added to document #{doc_id}")
        elif remove_tag:
            doc_svc.untag_document(user, doc_id, remove_tag)
            print_success(f"Tag '{remove_tag}' removed from document #{doc_id}")
        else:
            # Show current tags
            tags = doc_svc.get_document_tags(doc_id)
            if tags:
                click.echo(f"Tags: {', '.join(t.name for t in tags)}")
            else:
                click.echo("No tags on this document.")
    except CDMSError as e:
        raise click.ClickException(str(e))
