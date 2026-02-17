"""Tests for auth_service."""

import pytest

from cdms.core.exceptions import AuthenticationError, SessionExpiredError


class TestLogin:
    def test_login_success(self, auth, admin_user, config):
        user = auth.login("testadmin", "adminpass1")
        assert user.username == "testadmin"
        assert config.session_path.exists()

    def test_login_wrong_password(self, auth, admin_user):
        with pytest.raises(AuthenticationError):
            auth.login("testadmin", "wrongpassword")

    def test_login_unknown_user(self, auth):
        with pytest.raises(AuthenticationError):
            auth.login("nonexistent", "password")

    def test_login_inactive_user(self, auth, admin_user, user_repo):
        user_repo.deactivate(admin_user.id)
        with pytest.raises(AuthenticationError):
            auth.login("testadmin", "adminpass1")


class TestSession:
    def test_get_current_user(self, auth, admin_user, config):
        auth.login("testadmin", "adminpass1")
        user = auth.get_current_user()
        assert user.id == admin_user.id

    def test_get_current_user_no_session(self, auth, config):
        with pytest.raises(AuthenticationError, match="Not logged in"):
            auth.get_current_user()

    def test_logout(self, auth, admin_user, config):
        auth.login("testadmin", "adminpass1")
        auth.logout()
        assert not config.session_path.exists()
        with pytest.raises(AuthenticationError):
            auth.get_current_user()


class TestPasswordHashing:
    def test_hash_password(self, auth):
        h = auth.hash_password("testpassword")
        assert h != "testpassword"
        assert h.startswith("$2b$")
