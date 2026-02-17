"""Tag management commands."""

import click

from cdms.core.enums import AuditAction, Role
from cdms.core.exceptions import CDMSError
from cdms.models.tag import TagRepository
from cdms.utils.decorators import require_auth, require_role
from cdms.utils.display import print_success, print_tag_table


@click.group("tag")
def tag_group():
    """Tag management."""
    pass


@tag_group.command("create")
@click.argument("name")
@require_auth
@require_role(Role.ADMIN, Role.ANALYST)
@click.pass_context
def create_tag(ctx, name):
    """Create a new tag."""
    try:
        tag_repo = TagRepository(ctx.obj["conn"])
        tag = tag_repo.create(name)
        ctx.obj["audit"].log(
            AuditAction.TAG_CREATE,
            user=ctx.obj["current_user"],
            resource=f"tag:{tag.id}",
            details={"name": name},
        )
        print_success(f"Tag '{tag.name}' created (ID: {tag.id})")
    except CDMSError as e:
        raise click.ClickException(str(e))


@tag_group.command("list")
@require_auth
@click.pass_context
def list_tags(ctx):
    """List all tags."""
    tag_repo = TagRepository(ctx.obj["conn"])
    tags = tag_repo.list_all()
    if not tags:
        click.echo("No tags found.")
        return
    print_tag_table(tags)


@tag_group.command("delete")
@click.argument("tag_id", type=int)
@click.confirmation_option(prompt="Are you sure you want to delete this tag?")
@require_auth
@require_role(Role.ADMIN)
@click.pass_context
def delete_tag(ctx, tag_id):
    """Delete a tag."""
    try:
        tag_repo = TagRepository(ctx.obj["conn"])
        tag = tag_repo.get_by_id(tag_id)
        tag_repo.delete(tag_id)
        ctx.obj["audit"].log(
            AuditAction.TAG_DELETE,
            user=ctx.obj["current_user"],
            resource=f"tag:{tag_id}",
            details={"name": tag.name},
        )
        print_success(f"Tag '{tag.name}' deleted")
    except CDMSError as e:
        raise click.ClickException(str(e))
