"""
Google Sheets OAuth Helper for ScholarSetu.
Handles authentication and returns an authorized gspread client.
"""
import os
import tempfile
from functools import partial
from google.auth.exceptions import RefreshError
from google.oauth2.credentials import Credentials
from google.auth.transport.requests import Request
from google_auth_oauthlib.flow import InstalledAppFlow
import gspread

SCOPES = [
    "https://www.googleapis.com/auth/spreadsheets",
    "https://www.googleapis.com/auth/drive"
]

GOOGLE_HTTP_TIMEOUT = (5, 20)
GOOGLE_OAUTH_REFRESH_TIMEOUT = 10
SHEETS_API_URL = "https://sheets.googleapis.com/v4/spreadsheets"


class GoogleSheetsAuthorizationError(Exception):
    """Raised when the saved Google OAuth credentials need attention."""


def _oauth_paths(token_path=None, cred_path=None):
    return (
        token_path or os.getenv("GOOGLE_OAUTH_TOKEN", "token.json"),
        cred_path or os.getenv("GOOGLE_OAUTH_CREDENTIALS", "credentials.json"),
    )


def _save_token(token_path, creds):
    token_dir = os.path.dirname(os.path.abspath(token_path))
    os.makedirs(token_dir, exist_ok=True)
    with tempfile.NamedTemporaryFile(
        mode="w", encoding="utf-8", dir=token_dir,
        prefix=".google-oauth-", suffix=".tmp", delete=False
    ) as token_file:
        token_file.write(creds.to_json())
        temporary_path = token_file.name
    try:
        os.replace(temporary_path, token_path)
    except Exception:
        # Remove only the temporary file created above; preserve the prior token.
        try:
            os.unlink(temporary_path)
        except OSError:
            pass
        raise


def get_gspread_client():
    """
    Returns an authorized gspread client using OAuth credentials.
    Uses the saved token; reauthorization is run explicitly through the Flask CLI.
    """
    token_path, cred_path = _oauth_paths()

    creds = None

    if os.path.exists(token_path):
        try:
            creds = Credentials.from_authorized_user_file(token_path, SCOPES)
        except Exception:
            raise GoogleSheetsAuthorizationError(
                "The saved Google OAuth token could not be read. It was left in place. "
                "Run 'flask reauthorize-google-sheets' from a browser-capable environment."
            ) from None

    if not creds or not creds.valid:
        if creds and creds.refresh_token:
            try:
                refresh_request = partial(
                    Request(),
                    timeout=GOOGLE_OAUTH_REFRESH_TIMEOUT
                )
                creds.refresh(refresh_request)
            except RefreshError as exc:
                if "invalid_grant" in str(exc).lower():
                    message = (
                        "Google rejected the saved refresh token (invalid_grant). It may have expired or been revoked. "
                        "Run 'flask reauthorize-google-sheets' from a browser-capable environment."
                    )
                else:
                    message = (
                        "Google could not refresh the saved OAuth token. Check the network and "
                        "OAuth configuration, then retry or reauthorize with 'flask reauthorize-google-sheets'."
                    )
                raise GoogleSheetsAuthorizationError(message) from None
            _save_token(token_path, creds)
        else:
            if not os.path.exists(cred_path):
                raise GoogleSheetsAuthorizationError(
                    "Google OAuth client credentials were not found. Check GOOGLE_OAUTH_CREDENTIALS."
                )
            raise GoogleSheetsAuthorizationError(
                "Google OAuth authorization is required. Run 'flask reauthorize-google-sheets' "
                "from a browser-capable environment."
            )

    client = gspread.authorize(creds)
    client.set_timeout(GOOGLE_HTTP_TIMEOUT)
    return client


def create_spreadsheet(client, title, row_count, column_count):
    """Create a private spreadsheet and return metadata from the create response."""
    response = client.http_client.request(
        "post",
        SHEETS_API_URL,
        params={"fields": "spreadsheetId,spreadsheetUrl,sheets.properties"},
        json={
            "properties": {"title": title},
            "sheets": [{
                "properties": {
                    "title": "Students",
                    "gridProperties": {
                        "rowCount": max(1000, row_count),
                        "columnCount": max(26, column_count)
                    }
                }
            }]
        }
    )
    metadata = response.json()
    if not metadata.get("spreadsheetId") or not metadata.get("sheets"):
        raise ValueError("Google did not return spreadsheet and worksheet metadata.")
    return metadata


def batch_update_spreadsheet(client, spreadsheet_id, requests):
    """Apply values, formatting, and protections in one Sheets API batch."""
    response = client.http_client.request(
        "post",
        f"{SHEETS_API_URL}/{spreadsheet_id}:batchUpdate",
        json={"requests": requests}
    )
    return response.json()


def verify_protected_range_additions(requests, response, allowed_editor_emails=None):
    """Return created protection IDs, failing if Google did not confirm every lock."""
    replies = response.get("replies") if isinstance(response, dict) else None
    if not isinstance(replies, list) or len(replies) != len(requests):
        raise RuntimeError("Google did not return a complete protected-range batch response.")

    allowed_emails = {
        email.strip().casefold()
        for email in (allowed_editor_emails or ())
        if isinstance(email, str) and email.strip()
    }
    protection_ids = {}
    for index, request in enumerate(requests):
        add_request = request.get("addProtectedRange")
        if not add_request:
            continue

        reply = replies[index] or {}
        added = reply.get("addProtectedRange", {}).get("protectedRange", {})
        protection_id = added.get("protectedRangeId")
        if not isinstance(protection_id, int):
            raise RuntimeError("Google did not confirm a protected range was created.")
        if added.get("warningOnly") is True:
            raise RuntimeError("Google created a warning-only range instead of a lock.")

        expected = add_request.get("protectedRange", {})
        if added.get("range") != expected.get("range"):
            raise RuntimeError("Google did not confirm the requested protected range boundaries.")

        description = expected.get("description")
        if added.get("description") != description:
            raise RuntimeError("Google did not confirm the requested protected range description.")

        expected_editors = expected.get("editors") or {}
        expected_users = {
            email.strip().casefold()
            for email in (expected_editors.get("users") or ())
            if isinstance(email, str) and email.strip()
        }
        editors = added.get("editors") or {}
        returned_users = {
            email.strip().casefold()
            for email in (editors.get("users") or ())
            if isinstance(email, str) and email.strip()
        }
        if (
            editors.get("groups")
            or editors.get("domainUsersCanEdit") is True
        ):
            raise RuntimeError("Google allowed additional editors on a protected range.")
        if not returned_users.issubset(allowed_emails):
            raise RuntimeError("Google allowed additional editors on a protected range.")
        if not expected_users.issubset(returned_users):
            raise RuntimeError("Google did not confirm required protected-range editor permissions.")
        if not description or description in protection_ids:
            raise RuntimeError("Protected-range descriptions must be present and unique.")
        protection_ids[description] = protection_id

    return protection_ids


def reauthorize_google_sheets(token_path=None, cred_path=None):
    """Run an interactive OAuth flow and replace the token only after success."""
    token_path, cred_path = _oauth_paths(token_path, cred_path)
    if not os.path.exists(cred_path):
        raise GoogleSheetsAuthorizationError(
            "Google OAuth client credentials were not found. Check GOOGLE_OAUTH_CREDENTIALS."
        )

    try:
        flow = InstalledAppFlow.from_client_secrets_file(cred_path, SCOPES)
        creds = flow.run_local_server(port=0, access_type="offline", prompt="consent")
        if not creds.refresh_token:
            raise GoogleSheetsAuthorizationError(
                "Google did not return a refresh token. Retry authorization and approve offline access."
            )
        _save_token(token_path, creds)
    except GoogleSheetsAuthorizationError:
        raise
    except Exception as exc:
        raise GoogleSheetsAuthorizationError(
            "Google OAuth reauthorization did not complete. The previous token was left in place."
        ) from None
