"""Integration tests using Click CliRunner."""

import os
import tempfile

import pytest
from click.testing import CliRunner

from cdms.cli.main import cli
from cdms.core.config import Config


@pytest.fixture
def runner(tmp_path):
    """CliRunner that points CDMS_DATA_DIR to a temp dir."""
    data_dir = tmp_path / "data"
    data_dir.mkdir()
    (data_dir / "files").mkdir()
    env = {"CDMS_DATA_DIR": str(data_dir)}
    r = CliRunner(env=env)
    # Initialize DB
    result = r.invoke(cli, ["init"])
    assert result.exit_code == 0
    return r


def _login(runner, username="admin", password="changeme"):
    return runner.invoke(cli, ["login", "-u", username, "-p", password])


class TestInit:
    def test_init(self, tmp_path):
        data_dir = tmp_path / "data"
        data_dir.mkdir()
        (data_dir / "files").mkdir()
        env = {"CDMS_DATA_DIR": str(data_dir)}
        r = CliRunner(env=env)
        result = r.invoke(cli, ["init"])
        assert result.exit_code == 0
        assert "Database initialized" in result.output


class TestAuth:
    def test_login_success(self, runner):
        result = _login(runner)
        assert result.exit_code == 0
        assert "Welcome" in result.output

    def test_login_wrong_password(self, runner):
        result = runner.invoke(cli, ["login", "-u", "admin", "-p", "wrong"])
        assert result.exit_code != 0

    def test_whoami(self, runner):
        _login(runner)
        result = runner.invoke(cli, ["whoami"])
        assert result.exit_code == 0
        assert "admin" in result.output

    def test_logout(self, runner):
        _login(runner)
        result = runner.invoke(cli, ["logout"])
        assert result.exit_code == 0
        assert "Logged out" in result.output


class TestUserManagement:
    def test_create_user(self, runner):
        _login(runner)
        result = runner.invoke(
            cli,
            ["user", "create", "-u", "analyst1", "-p", "analyst123",
             "-r", "analyst", "-c", "S", "-n", "Analyst One", "-e", "a@a.com"],
            input="analyst123\n",  # confirmation prompt
        )
        assert result.exit_code == 0
        assert "created" in result.output.lower()

    def test_list_users(self, runner):
        _login(runner)
        result = runner.invoke(cli, ["user", "list"])
        assert result.exit_code == 0
        assert "admin" in result.output


class TestDocumentOperations:
    def test_create_and_list(self, runner):
        _login(runner)
        result = runner.invoke(
            cli, ["doc", "create", "-t", "Test Doc", "-c", "U", "-d", "A test"]
        )
        assert result.exit_code == 0
        assert "created" in result.output.lower()

        result = runner.invoke(cli, ["doc", "list"])
        assert result.exit_code == 0
        assert "Test Doc" in result.output

    def test_read_document(self, runner):
        _login(runner)
        runner.invoke(
            cli, ["doc", "create", "-t", "Readable", "-c", "U", "--content", "body text"]
        )
        result = runner.invoke(cli, ["doc", "read", "1"])
        assert result.exit_code == 0
        assert "Readable" in result.output

    def test_search(self, runner):
        _login(runner)
        runner.invoke(
            cli, ["doc", "create", "-t", "Alpha Project", "-c", "U",
                  "--content", "The alpha project is important"]
        )
        result = runner.invoke(cli, ["doc", "search", "alpha"])
        assert result.exit_code == 0
        assert "Alpha" in result.output

    def test_upload_download(self, runner, tmp_path):
        _login(runner)
        runner.invoke(
            cli, ["doc", "create", "-t", "File Doc", "-c", "U"]
        )
        # Create temp file to upload
        test_file = tmp_path / "upload.txt"
        test_file.write_text("secret content")

        result = runner.invoke(cli, ["doc", "upload", "1", str(test_file)])
        assert result.exit_code == 0
        assert "uploaded" in result.output.lower()

        out_dir = tmp_path / "downloads"
        out_dir.mkdir()
        result = runner.invoke(cli, ["doc", "download", "1", "-o", str(out_dir)])
        assert result.exit_code == 0
        downloaded = out_dir / "upload.txt"
        assert downloaded.exists()
        assert downloaded.read_text() == "secret content"


class TestTags:
    def test_tag_workflow(self, runner):
        _login(runner)
        # Create tag
        result = runner.invoke(cli, ["tag", "create", "intel"])
        assert result.exit_code == 0
        assert "created" in result.output.lower()

        # List tags
        result = runner.invoke(cli, ["tag", "list"])
        assert result.exit_code == 0
        assert "intel" in result.output

        # Create doc and tag it
        runner.invoke(cli, ["doc", "create", "-t", "Tagged Doc", "-c", "U"])
        result = runner.invoke(cli, ["doc", "tag", "1", "--add", "intel"])
        assert result.exit_code == 0


class TestAudit:
    def test_audit_view(self, runner):
        _login(runner)
        # Do some actions to generate audit logs
        runner.invoke(cli, ["doc", "create", "-t", "Audit Test", "-c", "U"])
        result = runner.invoke(cli, ["audit", "view"])
        assert result.exit_code == 0

    def test_audit_export_json(self, runner, tmp_path):
        _login(runner)
        out_file = tmp_path / "audit.json"
        result = runner.invoke(cli, ["audit", "export", "-f", "json", "-o", str(out_file)])
        assert result.exit_code == 0
        assert out_file.exists()
