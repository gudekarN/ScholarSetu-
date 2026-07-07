"""
Google Sheets OAuth Helper for ScholarSetu.
Handles authentication and returns an authorized gspread client.
"""
import os
from google.oauth2.credentials import Credentials
from google.auth.transport.requests import Request
from google_auth_oauthlib.flow import InstalledAppFlow
import gspread

SCOPES = [
    "https://www.googleapis.com/auth/spreadsheets",
    "https://www.googleapis.com/auth/drive"
]


def get_gspread_client():
    """
    Returns an authorized gspread client using OAuth credentials.
    On first run, opens browser for user login. After that, uses saved token.
    """
    token_path = os.getenv("GOOGLE_OAUTH_TOKEN", "token.json")
    cred_path = os.getenv("GOOGLE_OAUTH_CREDENTIALS", "credentials.json")

    creds = None

    if os.path.exists(token_path):
        try:
            creds = Credentials.from_authorized_user_file(token_path, SCOPES)
        except Exception:
            os.remove(token_path)
            creds = None

    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
            with open(token_path, "w") as token_file:
                token_file.write(creds.to_json())
        else:
            if not os.path.exists(cred_path):
                raise FileNotFoundError(
                    f"OAuth credentials file not found: {cred_path}"
                )
            raise Exception(
                "Google Auth token missing or expired without a refresh token. "
                "Admin must re-authenticate locally by running the app once with browser access."
            )

    return gspread.authorize(creds)
