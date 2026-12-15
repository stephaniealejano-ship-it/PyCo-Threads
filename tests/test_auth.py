import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

from pycothreads import db


class SupabaseAuthTests(unittest.TestCase):
    def make_response(self, app_metadata, user_metadata=None, expires_at=1800000000):
        return SimpleNamespace(
            user=SimpleNamespace(
                email="shopper@example.com",
                app_metadata=app_metadata,
                user_metadata=user_metadata or {},
            ),
            session=SimpleNamespace(
                access_token="access-token",
                refresh_token="refresh-token",
                expires_at=expires_at,
                expires_in=3600,
            ),
        )

    def test_authenticate_user_uses_supabase_and_returns_admin_session(self):
        auth = Mock()
        auth.sign_in_with_password.return_value = self.make_response({"role": "admin"})
        with patch("pycothreads.db._new_client", return_value=SimpleNamespace(auth=auth)):
            session = db.authenticate_user("shopper@example.com", "password")

        auth.sign_in_with_password.assert_called_once_with(
            {"email": "shopper@example.com", "password": "password"}
        )
        self.assertEqual(session["role"], "admin")
        self.assertEqual(session["access_token"], "access-token")
        self.assertEqual(session["refresh_token"], "refresh-token")

    def test_untrusted_or_missing_role_defaults_to_customer(self):
        auth = Mock()
        auth.sign_in_with_password.return_value = self.make_response(
            {},
            user_metadata={"role": "admin"},
        )
        with patch("pycothreads.db._new_client", return_value=SimpleNamespace(auth=auth)):
            session = db.authenticate_user("shopper@example.com", "password")

        self.assertEqual(session["role"], "user")

    def test_refresh_uses_refresh_token_and_updates_expiration(self):
        auth = Mock()
        auth.refresh_session.return_value = self.make_response(
            {"role": "user"},
            expires_at=1900000000,
        )
        with patch("pycothreads.db._new_client", return_value=SimpleNamespace(auth=auth)):
            session = db.refresh_auth_session("old-refresh-token")

        auth.refresh_session.assert_called_once_with("old-refresh-token")
        self.assertEqual(session["expires_at"], 1900000000)

    def test_logout_revokes_the_supabase_session(self):
        auth = Mock()
        with patch("pycothreads.db._new_client", return_value=SimpleNamespace(auth=auth)):
            db.revoke_auth_session("access-token", "refresh-token")

        auth.set_session.assert_called_once_with("access-token", "refresh-token")
        auth.sign_out.assert_called_once_with()


if __name__ == "__main__":
    unittest.main()
