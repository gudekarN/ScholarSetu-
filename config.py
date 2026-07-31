import os
from dotenv import load_dotenv

load_dotenv()

class Config:
    _secret_key = os.getenv('SECRET_KEY')
    if not _secret_key:
        raise RuntimeError(
            "SECRET_KEY is not set. Add it to your .env file before starting the app."
        )
    SECRET_KEY = _secret_key

    # Session cookie security
    SESSION_COOKIE_SECURE   = os.environ.get('FLASK_ENV') == 'production'
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = 'Lax'
    SQLALCHEMY_DATABASE_URI=os.getenv("DATABASE_URL")
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SUPERADMIN_EMAIL=os.getenv("SUPERADMIN_EMAIL")
    SUPERADMIN_PASSWORD_HASH=os.getenv("SUPERADMIN_PASSWORD_HASH")

    if not os.getenv("SUPERADMIN_PASSWORD_HASH"):
        raise RuntimeError("SUPERADMIN_PASSWORD_HASH missing in .env — run: python -c \"from werkzeug.security import generate_password_hash; print(generate_password_hash('your_password'))\"")

    MAIL_SERVER   = 'smtp-relay.brevo.com'
    MAIL_PORT     = 587
    MAIL_USE_TLS  = True
    MAIL_USERNAME = os.getenv('MAIL_USERNAME')
    MAIL_PASSWORD = os.getenv('MAIL_PASSWORD')
    MAIL_DEFAULT_SENDER = ("ScholarSetu", "gudekarnihar96@gmail.com")
    MAIL_SENDER_EMAIL = os.getenv("MAIL_SENDER_EMAIL", "noreply@scholarsetu.in")
    MAIL_SENDER_NAME = os.getenv("MAIL_SENDER_NAME", "ScholarSetu")

    # Google Sheets OAuth
    # GOOGLE_OAUTH_CREDENTIALS = os.getenv("GOOGLE_OAUTH_CREDENTIALS", "credentials.json")
    # GOOGLE_OAUTH_TOKEN = os.getenv("GOOGLE_OAUTH_TOKEN", "token.json")