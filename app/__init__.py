from config import Config
from flask import Flask, render_template
from .routes import main_bp, auth_bp, admin_bp, student_bp, superadmin_bp
from .extensions import db, mail, csrf, limiter, migrate
from .services.google_sheets import reauthorize_google_sheets, GoogleSheetsAuthorizationError

def create_app():

    app=Flask(__name__)
    app.config.from_object(Config)

    db.init_app(app)
    migrate.init_app(app, db)
    mail.init_app(app)
    csrf.init_app(app)
    limiter.init_app(app)

    with app.app_context():
        db.create_all()
        
                # Add extra_data column if it doesn't exist yet
        from sqlalchemy import text, inspect
        with db.engine.connect() as conn:
            inspector = inspect(db.engine)
            columns = [col['name'] for col in inspector.get_columns('student_scholarship_data')]
            if 'extra_data' not in columns:
                conn.execute(text('ALTER TABLE student_scholarship_data ADD COLUMN extra_data TEXT'))
                conn.commit()

            # Add custom_name column to google_sheets if it doesn't exist
            if inspector.has_table('google_sheets'):
                gs_columns = [col['name'] for col in inspector.get_columns('google_sheets')]
                if 'custom_name' not in gs_columns:
                    conn.execute(text('ALTER TABLE google_sheets ADD COLUMN custom_name VARCHAR(100)'))
                    conn.commit()

    app.register_blueprint(main_bp)
    app.register_blueprint(auth_bp)
    app.register_blueprint(admin_bp)
    app.register_blueprint(student_bp)
    app.register_blueprint(superadmin_bp)

    @app.cli.command("reauthorize-google-sheets")
    def reauthorize_google_sheets_command():
        """Refresh the local Google Sheets OAuth token in a browser."""
        import click
        try:
            reauthorize_google_sheets(
                token_path=app.config["GOOGLE_OAUTH_TOKEN"],
                cred_path=app.config["GOOGLE_OAUTH_CREDENTIALS"],
            )
        except GoogleSheetsAuthorizationError as exc:
            raise click.ClickException(str(exc)) from None
        click.echo("Google Sheets OAuth authorization saved successfully.")

    # CSRF error handler
    from flask_wtf.csrf import CSRFError

    @app.errorhandler(CSRFError)
    def handle_csrf_error(e):
        return render_template("csrf_error.html", reason=e.description), 400

    @app.errorhandler(429)
    def ratelimit_handler(e):
        return render_template("429.html"), 429

    return app
