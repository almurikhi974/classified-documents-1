"""Flask web interface for CDMS."""

import io
import secrets
import tempfile
from functools import wraps
from pathlib import Path

from flask import (
    Flask,
    abort,
    flash,
    g,
    redirect,
    render_template,
    request,
    send_file,
    session,
    url_for,
)

from cdms.core.config import Config
from cdms.core.database import get_connection, initialize_database
from cdms.core.enums import AuditAction, Classification, Role
from cdms.core.exceptions import (
    AuthenticationError,
    AuthorizationError,
    CDMSError,
    ClearanceError,
    DuplicateError,
    NotFoundError,
    ValidationError,
)
from cdms.models.tag import TagRepository
from cdms.models.user import User, UserRepository
from cdms.services.audit_service import AuditService
from cdms.services.auth_service import AuthService
from cdms.services.crypto_service import CryptoService
from cdms.services.document_service import DocumentService


def create_app(config: Config | None = None) -> Flask:
    """Application factory."""
    app = Flask(__name__, template_folder=Path(__file__).parent / "templates")
    app.secret_key = secrets.token_hex(32)

    if config is None:
        config = Config()
    app.config["CDMS_CONFIG"] = config

    # Ensure database exists
    if not config.db_path.exists():
        initialize_database(config)

    # --- Per-request services ---

    @app.before_request
    def _open_services():
        cfg = app.config["CDMS_CONFIG"]
        g.conn = get_connection(cfg)
        g.audit = AuditService(g.conn)
        g.crypto = CryptoService(cfg)
        g.auth = AuthService(g.conn, cfg, g.audit)
        g.doc_service = DocumentService(g.conn, cfg, g.audit, g.crypto)
        g.user_repo = UserRepository(g.conn)
        g.tag_repo = TagRepository(g.conn)
        g.current_user = None
        if "user_id" in session:
            try:
                g.current_user = g.user_repo.get_by_id(session["user_id"])
                if not g.current_user.is_active:
                    session.clear()
                    g.current_user = None
            except NotFoundError:
                session.clear()

    @app.teardown_appcontext
    def _close_connection(exc):
        conn = g.pop("conn", None)
        if conn is not None:
            conn.close()

    # --- Template context ---

    @app.context_processor
    def _inject_globals():
        return {
            "current_user": g.get("current_user"),
            "Classification": Classification,
            "Role": Role,
        }

    # --- Decorators ---

    def login_required(f):
        @wraps(f)
        def wrapper(*args, **kwargs):
            if g.current_user is None:
                flash("Please log in to continue.", "warning")
                return redirect(url_for("login"))
            return f(*args, **kwargs)
        return wrapper

    def admin_required(f):
        @wraps(f)
        @login_required
        def wrapper(*args, **kwargs):
            if g.current_user.role != Role.ADMIN:
                abort(403)
            return f(*args, **kwargs)
        return wrapper

    def write_required(f):
        @wraps(f)
        @login_required
        def wrapper(*args, **kwargs):
            if g.current_user.role == Role.VIEWER:
                abort(403)
            return f(*args, **kwargs)
        return wrapper

    # --- Auth routes ---

    @app.route("/login", methods=["GET", "POST"])
    def login():
        if g.current_user:
            return redirect(url_for("dashboard"))
        if request.method == "POST":
            username = request.form.get("username", "").strip()
            password = request.form.get("password", "")
            try:
                user = g.auth.login(username, password)
                session["user_id"] = user.id
                flash(f"Welcome, {user.full_name or user.username}!", "success")
                return redirect(url_for("dashboard"))
            except AuthenticationError as e:
                flash(str(e), "error")
        return render_template("login.html")

    @app.route("/logout", methods=["POST"])
    @login_required
    def logout():
        g.audit.log(AuditAction.LOGOUT, user=g.current_user)
        session.clear()
        flash("You have been logged out.", "success")
        return redirect(url_for("login"))

    # --- Dashboard ---

    @app.route("/")
    @login_required
    def dashboard():
        query = request.args.get("q", "").strip()
        tag = request.args.get("tag", "").strip()
        if query:
            docs = g.doc_service.search_documents(g.current_user, query)
        else:
            docs = g.doc_service.list_documents(
                g.current_user,
                tag_name=tag or None,
            )
        tags = g.tag_repo.list_all()
        return render_template("dashboard.html", docs=docs, query=query, tag=tag, tags=tags)

    # --- Document CRUD ---

    @app.route("/documents/new", methods=["GET", "POST"])
    @write_required
    def document_new():
        if request.method == "POST":
            try:
                cls = Classification.from_str(request.form["classification"])
                doc = g.doc_service.create_document(
                    user=g.current_user,
                    title=request.form["title"].strip(),
                    classification=cls,
                    description=request.form.get("description", "").strip(),
                    content=request.form.get("content", "").strip(),
                )
                flash("Document created.", "success")
                return redirect(url_for("document_detail", doc_id=doc.id))
            except (CDMSError, ValueError) as e:
                flash(str(e), "error")
        return render_template("document_form.html", doc=None)

    @app.route("/documents/<int:doc_id>")
    @login_required
    def document_detail(doc_id):
        try:
            doc = g.doc_service.read_document(g.current_user, doc_id)
        except (NotFoundError, ClearanceError) as e:
            flash(str(e), "error")
            return redirect(url_for("dashboard"))
        tags = g.doc_service.get_document_tags(doc_id)
        all_tags = g.tag_repo.list_all()
        # Check if user can write this doc
        can_write = g.current_user.role == Role.ADMIN or (
            g.current_user.role == Role.ANALYST and doc.author_id == g.current_user.id
        )
        return render_template(
            "document_detail.html",
            doc=doc,
            tags=tags,
            all_tags=all_tags,
            can_write=can_write,
        )

    @app.route("/documents/<int:doc_id>/edit", methods=["GET", "POST"])
    @write_required
    def document_edit(doc_id):
        try:
            doc = g.doc_service.read_document(g.current_user, doc_id)
        except (NotFoundError, ClearanceError) as e:
            flash(str(e), "error")
            return redirect(url_for("dashboard"))
        if request.method == "POST":
            try:
                kwargs = {}
                title = request.form.get("title", "").strip()
                if title:
                    kwargs["title"] = title
                desc = request.form.get("description", "").strip()
                kwargs["description"] = desc
                content = request.form.get("content", "").strip()
                kwargs["content"] = content
                cls_str = request.form.get("classification")
                if cls_str:
                    kwargs["classification"] = Classification.from_str(cls_str)
                g.doc_service.update_document(g.current_user, doc_id, **kwargs)
                flash("Document updated.", "success")
                return redirect(url_for("document_detail", doc_id=doc_id))
            except (CDMSError, ValueError) as e:
                flash(str(e), "error")
        return render_template("document_form.html", doc=doc)

    @app.route("/documents/<int:doc_id>/delete", methods=["POST"])
    @write_required
    def document_delete(doc_id):
        try:
            g.doc_service.delete_document(g.current_user, doc_id)
            flash("Document deleted.", "success")
        except CDMSError as e:
            flash(str(e), "error")
        return redirect(url_for("dashboard"))

    @app.route("/documents/<int:doc_id>/upload", methods=["POST"])
    @write_required
    def document_upload(doc_id):
        uploaded = request.files.get("file")
        if not uploaded or uploaded.filename == "":
            flash("No file selected.", "error")
            return redirect(url_for("document_detail", doc_id=doc_id))
        try:
            with tempfile.NamedTemporaryFile(delete=False, suffix="_" + uploaded.filename) as tmp:
                uploaded.save(tmp)
                tmp_path = Path(tmp.name)
            g.doc_service.upload_file(g.current_user, doc_id, tmp_path)
            tmp_path.unlink(missing_ok=True)
            flash("File uploaded.", "success")
        except CDMSError as e:
            flash(str(e), "error")
        return redirect(url_for("document_detail", doc_id=doc_id))

    @app.route("/documents/<int:doc_id>/download")
    @login_required
    def document_download(doc_id):
        try:
            doc = g.doc_service.read_document(g.current_user, doc_id)
            if not doc.file_path:
                flash("No file attached to this document.", "error")
                return redirect(url_for("document_detail", doc_id=doc_id))
            data = g.crypto.decrypt_file(doc.file_path)
            g.audit.log(
                AuditAction.DOC_DOWNLOAD,
                user=g.current_user,
                resource=f"doc:{doc_id}",
                details={"filename": doc.original_filename},
            )
            return send_file(
                io.BytesIO(data),
                download_name=doc.original_filename or f"document_{doc_id}",
                as_attachment=True,
            )
        except CDMSError as e:
            flash(str(e), "error")
            return redirect(url_for("document_detail", doc_id=doc_id))

    @app.route("/documents/<int:doc_id>/tags", methods=["POST"])
    @write_required
    def document_tags(doc_id):
        action = request.form.get("action")
        tag_name = request.form.get("tag_name", "").strip()
        if not tag_name:
            flash("Tag name is required.", "error")
            return redirect(url_for("document_detail", doc_id=doc_id))
        try:
            if action == "add":
                g.doc_service.tag_document(g.current_user, doc_id, tag_name)
                flash(f"Tag '{tag_name}' added.", "success")
            elif action == "remove":
                g.doc_service.untag_document(g.current_user, doc_id, tag_name)
                flash(f"Tag '{tag_name}' removed.", "success")
        except CDMSError as e:
            flash(str(e), "error")
        return redirect(url_for("document_detail", doc_id=doc_id))

    # --- User management (admin) ---

    @app.route("/users")
    @admin_required
    def users():
        all_users = g.user_repo.list_all(include_inactive=True)
        return render_template("users.html", users=all_users)

    @app.route("/users/new", methods=["GET", "POST"])
    @admin_required
    def user_new():
        if request.method == "POST":
            try:
                role = Role.from_str(request.form["role"])
                clearance = Classification.from_str(request.form["clearance"])
                password = request.form["password"]
                if len(password) < 8:
                    raise ValidationError("Password must be at least 8 characters.")
                pw_hash = g.auth.hash_password(password)
                user = g.user_repo.create(
                    username=request.form["username"].strip(),
                    password_hash=pw_hash,
                    role=role,
                    clearance_level=clearance,
                    full_name=request.form.get("full_name", "").strip(),
                    email=request.form.get("email", "").strip(),
                )
                g.audit.log(
                    AuditAction.USER_CREATE,
                    user=g.current_user,
                    resource=f"user:{user.id}",
                    details={"username": user.username},
                )
                flash(f"User '{user.username}' created.", "success")
                return redirect(url_for("users"))
            except (CDMSError, ValueError) as e:
                flash(str(e), "error")
        return render_template("user_form.html", edit_user=None)

    @app.route("/users/<int:user_id>/edit", methods=["GET", "POST"])
    @admin_required
    def user_edit(user_id):
        try:
            edit_user = g.user_repo.get_by_id(user_id)
        except NotFoundError:
            flash("User not found.", "error")
            return redirect(url_for("users"))
        if request.method == "POST":
            try:
                kwargs = {}
                role_str = request.form.get("role")
                if role_str:
                    kwargs["role"] = Role.from_str(role_str)
                clearance_str = request.form.get("clearance")
                if clearance_str:
                    kwargs["clearance_level"] = Classification.from_str(clearance_str)
                full_name = request.form.get("full_name", "").strip()
                kwargs["full_name"] = full_name
                email = request.form.get("email", "").strip()
                kwargs["email"] = email
                g.user_repo.update(user_id, **kwargs)
                g.audit.log(
                    AuditAction.USER_UPDATE,
                    user=g.current_user,
                    resource=f"user:{user_id}",
                    details={"fields": list(kwargs.keys())},
                )
                flash("User updated.", "success")
                return redirect(url_for("users"))
            except (CDMSError, ValueError) as e:
                flash(str(e), "error")
        return render_template("user_form.html", edit_user=edit_user)

    @app.route("/users/<int:user_id>/deactivate", methods=["POST"])
    @admin_required
    def user_deactivate(user_id):
        try:
            g.user_repo.deactivate(user_id)
            g.audit.log(
                AuditAction.USER_DELETE,
                user=g.current_user,
                resource=f"user:{user_id}",
            )
            flash("User deactivated.", "success")
        except CDMSError as e:
            flash(str(e), "error")
        return redirect(url_for("users"))

    @app.route("/users/<int:user_id>/password", methods=["POST"])
    @admin_required
    def user_password(user_id):
        password = request.form.get("password", "")
        if len(password) < 8:
            flash("Password must be at least 8 characters.", "error")
            return redirect(url_for("user_edit", user_id=user_id))
        try:
            pw_hash = g.auth.hash_password(password)
            g.user_repo.update(user_id, password_hash=pw_hash)
            g.audit.log(
                AuditAction.USER_PASSWD,
                user=g.current_user,
                resource=f"user:{user_id}",
            )
            flash("Password reset.", "success")
        except CDMSError as e:
            flash(str(e), "error")
        return redirect(url_for("user_edit", user_id=user_id))

    # --- Audit ---

    @app.route("/audit")
    @admin_required
    def audit():
        action_filter = request.args.get("action", "").strip()
        user_filter = request.args.get("user", "").strip()
        page = max(1, request.args.get("page", 1, type=int))
        limit = 50
        offset = (page - 1) * limit
        action_enum = None
        if action_filter:
            try:
                action_enum = AuditAction(action_filter)
            except ValueError:
                pass
        logs = g.audit.list_logs(
            limit=limit,
            offset=offset,
            action=action_enum,
            username=user_filter or None,
        )
        g.audit.log(AuditAction.AUDIT_VIEW, user=g.current_user)
        return render_template(
            "audit.html",
            logs=logs,
            action_filter=action_filter,
            user_filter=user_filter,
            page=page,
            AuditAction=AuditAction,
        )

    # --- Tags ---

    @app.route("/tags")
    @login_required
    def tags():
        all_tags = g.tag_repo.list_all()
        return render_template("tags.html", tags=all_tags)

    @app.route("/tags/new", methods=["POST"])
    @write_required
    def tag_new():
        name = request.form.get("name", "").strip()
        if not name:
            flash("Tag name is required.", "error")
            return redirect(url_for("tags"))
        try:
            tag = g.tag_repo.create(name)
            g.audit.log(
                AuditAction.TAG_CREATE,
                user=g.current_user,
                resource=f"tag:{tag.id}",
                details={"name": name},
            )
            flash(f"Tag '{name}' created.", "success")
        except DuplicateError:
            flash(f"Tag '{name}' already exists.", "error")
        return redirect(url_for("tags"))

    @app.route("/tags/<int:tag_id>/delete", methods=["POST"])
    @admin_required
    def tag_delete(tag_id):
        try:
            tag = g.tag_repo.get_by_id(tag_id)
            g.tag_repo.delete(tag_id)
            g.audit.log(
                AuditAction.TAG_DELETE,
                user=g.current_user,
                resource=f"tag:{tag_id}",
                details={"name": tag.name},
            )
            flash(f"Tag '{tag.name}' deleted.", "success")
        except NotFoundError:
            flash("Tag not found.", "error")
        return redirect(url_for("tags"))

    # --- Error handlers ---

    @app.errorhandler(403)
    def forbidden(e):
        flash("You do not have permission to access this page.", "error")
        return redirect(url_for("dashboard"))

    @app.errorhandler(404)
    def not_found(e):
        flash("Page not found.", "error")
        return redirect(url_for("dashboard"))

    return app
