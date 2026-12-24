"""Unit test for the OAuth refresh timeout passed through google-auth Request."""
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.environ.setdefault("SECRET_KEY", "test-only-secret")
os.environ.setdefault("SUPERADMIN_PASSWORD_HASH", "test-only-hash")

from app.services import google_sheets


class FakeCredentials:
    valid = False
    refresh_token = "test-refresh-token"

    def refresh(self, request):
        request("https://oauth.example.test/token", method="POST", body=b"test")
        self.valid = True


class GoogleSheetsOAuthTimeoutTests(unittest.TestCase):
    def test_refresh_timeout_is_passed_to_request_call_and_sheet_timeout_is_preserved(self):
        credentials = FakeCredentials()
        request_callable = Mock()
        google_client = Mock()

        with tempfile.TemporaryDirectory() as temp_dir:
            token_path = Path(temp_dir) / "token.json"
            token_path.write_text("{}", encoding="utf-8")
            credentials_path = Path(temp_dir) / "credentials.json"

            with (
                patch.object(google_sheets, "_oauth_paths", return_value=(str(token_path), str(credentials_path))),
                patch.object(
                    google_sheets.Credentials,
                    "from_authorized_user_file",
                    return_value=credentials,
                ),
                patch.object(google_sheets, "Request", return_value=request_callable) as request_factory,
                patch.object(google_sheets, "_save_token") as save_token,
                patch.object(google_sheets.gspread, "authorize", return_value=google_client) as authorize,
            ):
                result = google_sheets.get_gspread_client()

        self.assertIs(result, google_client)
        request_factory.assert_called_once_with()
        request_callable.assert_called_once_with(
            "https://oauth.example.test/token",
            method="POST",
            body=b"test",
            timeout=google_sheets.GOOGLE_OAUTH_REFRESH_TIMEOUT,
        )
        save_token.assert_called_once_with(str(token_path), credentials)
        authorize.assert_called_once_with(credentials)
        google_client.set_timeout.assert_called_once_with(google_sheets.GOOGLE_HTTP_TIMEOUT)


if __name__ == "__main__":
    unittest.main()
