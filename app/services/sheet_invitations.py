"""Background delivery and retry support for Google Sheet invitations."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from email.message import EmailMessage
from email.utils import formataddr
from time import perf_counter
import smtplib
import ssl

from app.extensions import db
from app.models import College, GoogleSheets, SheetInvitations, Students


_executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="sheet-invitations")


def enqueue_sheet_invitations(app, invitation_ids):
    """Queue persisted invitations without making the HTTP request send SMTP."""
    invitation_ids = tuple(invitation_ids)
    if not invitation_ids:
        return True
    try:
        _executor.submit(_deliver_invitations, app, invitation_ids)
        return True
    except RuntimeError:
        app.logger.exception("Could not queue Google Sheet invitations")
        return False


def send_sheet_invitation(subject, sender_name, sender_email, recipient, body, config):
    """Send one invitation using a finite SMTP socket timeout."""
    timeout = float(config.get("MAIL_TIMEOUT", 15))
    if timeout <= 0:
        raise ValueError("MAIL_TIMEOUT must be greater than zero.")

    message = EmailMessage()
    message["Subject"] = subject
    message["From"] = formataddr((sender_name, sender_email))
    message["To"] = recipient
    message.set_content(body)

    server_name = config["MAIL_SERVER"]
    server_port = int(config["MAIL_PORT"])
    use_ssl = bool(config.get("MAIL_USE_SSL", False))
    use_tls = bool(config.get("MAIL_USE_TLS", False))
    context = ssl.create_default_context()

    if use_ssl:
        smtp_class = smtplib.SMTP_SSL
        smtp_kwargs = {"context": context}
    else:
        smtp_class = smtplib.SMTP
        smtp_kwargs = {}

    with smtp_class(server_name, server_port, timeout=timeout, **smtp_kwargs) as smtp:
        if use_tls and not use_ssl:
            smtp.ehlo()
            smtp.starttls(context=context)
            smtp.ehlo()
        username = config.get("MAIL_USERNAME")
        password = config.get("MAIL_PASSWORD")
        if username and password:
            smtp.login(username, password)
        smtp.send_message(message, from_addr=sender_email, to_addrs=[recipient])


def _deliver_invitations(app, invitation_ids):
    with app.app_context():
        for invitation_id in invitation_ids:
            try:
                _deliver_one(app, invitation_id)
            except Exception:
                app.logger.exception(
                    "Unhandled Google Sheet invitation worker error invitation_id=%s",
                    invitation_id
                )
                db.session.rollback()
        db.session.remove()


def _deliver_one(app, invitation_id):
    now = datetime.utcnow()
    claimed = SheetInvitations.query.filter_by(
        invitation_id=invitation_id,
        status="pending"
    ).update({
        "status": "sending",
        "attempt_count": SheetInvitations.attempt_count + 1,
        "updated_at": now,
        "last_error": None
    }, synchronize_session=False)
    db.session.commit()
    if claimed != 1:
        return

    invitation = db.session.get(SheetInvitations, invitation_id)
    smtp_started = None
    try:
        student = db.session.get(Students, invitation.student_id) if invitation else None
        sheet = db.session.get(GoogleSheets, invitation.sheet_id) if invitation else None
        college = db.session.get(College, sheet.college_id) if sheet else None
        if not invitation or not student or not sheet or not college:
            raise RuntimeError("Invitation data is incomplete.")

        message_body = (
            f"Hello {student.full_name},\n\n"
            "Your college has invited you to update the custom columns in the student data sheet.\n\n"
            f"Google Sheet: {sheet.google_sheet_url}\n\n"
            "The PRN and Full Name columns and the header row are protected. Follow your college's instructions when updating custom columns.\n\n"
            f"Regards,\n{college.college_name}"
        )
        smtp_started = perf_counter()
        app.logger.info(
            "sheet invitation timing operation=brevo_smtp status=start invitation_id=%s",
            invitation_id
        )
        send_sheet_invitation(
            subject=f"{college.college_name} student data sheet",
            sender_name=app.config["MAIL_SENDER_NAME"],
            sender_email=app.config["MAIL_SENDER_EMAIL"],
            recipient=invitation.recipient_email,
            body=message_body,
            config=app.config
        )
    except Exception as send_error:
        if smtp_started is not None:
            app.logger.warning(
                "sheet invitation timing operation=brevo_smtp status=error invitation_id=%s duration_ms=%.1f error_type=%s",
                invitation_id,
                (perf_counter() - smtp_started) * 1000,
                send_error.__class__.__name__
            )
        error_message = f"{send_error.__class__.__name__}: {send_error}"[:500]
        if invitation:
            invitation.status = "failed"
            invitation.last_error = error_message
            invitation.updated_at = datetime.utcnow()
        else:
            SheetInvitations.query.filter_by(
                invitation_id=invitation_id, status="sending"
            ).update({
                "status": "failed",
                "last_error": error_message,
                "updated_at": datetime.utcnow()
            }, synchronize_session=False)
        db.session.commit()
        app.logger.warning(
            "Google Sheet invitation failed invitation_id=%s student_id=%s error_type=%s",
            invitation_id,
            invitation.student_id if invitation else None,
            send_error.__class__.__name__
        )
        return

    app.logger.info(
        "sheet invitation timing operation=brevo_smtp status=ok invitation_id=%s duration_ms=%.1f",
        invitation_id,
        (perf_counter() - smtp_started) * 1000
    )
    invitation.status = "sent"
    invitation.last_error = None
    invitation.updated_at = datetime.utcnow()
    invitation.sent_at = invitation.updated_at
    db.session.commit()
    app.logger.info(
        "Google Sheet invitation sent invitation_id=%s student_id=%s",
        invitation.invitation_id,
        invitation.student_id
    )
