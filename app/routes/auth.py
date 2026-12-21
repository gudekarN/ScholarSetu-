from flask_mail import Message
from datetime import datetime, timedelta
from flask import jsonify, render_template, url_for, redirect, send_file, abort, current_app, flash
from flask import request, session 
from flask import Blueprint
from app.extensions import db, mail, limiter
from app.models import College, Students, SecretKeys, EmailVerifications, InviteTokens, PasswordResets
from werkzeug.security import generate_password_hash, check_password_hash
import os
import uuid
import secrets

# In-memory rate limit store (email -> last request timestamp)
_reset_rate_limit = {}
RESET_COOLDOWN_SECONDS = 60

auth_bp = Blueprint('auth', __name__, url_prefix="/auth")


@auth_bp.route("/login", methods=["GET", "POST"])
@limiter.limit("5 per minute")
def login():
    if request.method == "GET":
        active_tab = request.args.get('tab', 'student')
        return render_template("login.html", active_tab=active_tab)

    if request.method == "POST":
        email = request.form.get('email')
        password = request.form.get('password')
        role = request.form.get('role')

        if not email or not password or not role:
            return redirect(url_for('auth.login') + '?error=1')

        if role == 'admin':
            college = College.query.filter_by(admin_email=email).first()

            if college:
                decrypted_password = check_password_hash(college.password, password)

                if decrypted_password:
                    if college.status != True:
                        return redirect(url_for('auth.login') + '?error=pending&tab=admin')

                    session['user_id'] = college.college_id
                    session['role'] = role
                    return redirect(url_for('admin.dashboard'))

            return redirect(url_for('auth.login') + '?error=1&tab=admin')

        if role == 'student':
            student = Students.query.filter_by(email=email).first()

            if student:
                decrypted_password = check_password_hash(student.password, password)

                if decrypted_password:
                    if not student.is_verified:
                        return redirect(url_for('auth.login') + '?error=pending&tab=student')

                    if student.is_alumni:
                        return redirect(url_for('auth.login') + '?error=alumni&tab=student')

                    # Check if student's college is active
                    student_college = College.query.filter_by(college_id=student.college_id).first()
                    if not student_college or not student_college.status:
                        return redirect(url_for('auth.login') + '?error=college_inactive&tab=student')

                    session['user_id'] = student.student_id
                    session['role'] = role
                    return redirect(url_for('student.dashboard'))

            return redirect(url_for('auth.login') + '?error=1&tab=student')

        if role == "superadmin":
            if email == os.getenv("SUPERADMIN_EMAIL") and check_password_hash(
                os.getenv("SUPERADMIN_PASSWORD_HASH"), password
            ):
                session['user_id'] = email
                session['role'] = role
                return redirect(url_for('superadmin.dashboard'))

            secret_path = os.getenv("SUPERADMIN_SECRET_PATH", "default-change-me")
            return redirect(f'/superadmin/logME/{secret_path}?error=1')

    return render_template("login.html")


@auth_bp.route("/logout", methods=["POST"])
def logout():
    session.clear()
    return redirect(url_for('main.index'))


@auth_bp.route("/register-college", methods=["GET", "POST"])
@limiter.limit("10 per minute")
def register_college():
    if request.method == "GET":
        return render_template("register_college.html")

    if request.method == "POST":
        data = request.get_json()

        college_name = data.get('college_name')
        aishe_code   = data.get('aishe_code')
        secret_key   = data.get('secret_key')
        district     = data.get('district')
        college_type = data.get('college_type')
        admin_email  = data.get('admin_email')
        admin_phone  = data.get('admin_phone')
        admin_name   = data.get('admin_name')
        password     = data.get('password')

        # Validate phone — strip non-digits, handle +91 prefix, store as 10-digit string
        phone_digits = ''.join(filter(str.isdigit, admin_phone or ''))
        if len(phone_digits) == 12 and phone_digits.startswith('91'):
            phone_digits = phone_digits[2:]
        if len(phone_digits) != 10 or phone_digits[0] not in '6789':
            return jsonify({"success": False, "field": "admin_phone", "message": "Enter a valid 10-digit Indian mobile number"})
        admin_phone = phone_digits  # store as clean 10-digit string

        # Validate email format
        import re
        email_pattern = r'^[^\s@]+@[^\s@]+\.[^\s@]+$'
        if not admin_email or not re.match(email_pattern, admin_email):
            return jsonify({"success": False, "field": "admin_email", "message": "Enter a valid email address"})

        # Validate password length
        if not password or len(password) < 8:
            return jsonify({"success": False, "field": "password", "message": "Password must be at least 8 characters"})

        # Validate AISHE code format
        if not re.match(r'^C-\d{5}$', aisheCode_check := (aishe_code or '').upper()):
            return jsonify({"success": False, "field": "aishe_code", "message": "Invalid AISHE code format"})

        db_aishe_code  = College.query.filter_by(aishe_code=aishe_code).first()
        db_secret_key  = SecretKeys.query.filter_by(secret_key=secret_key, is_used=False).first()
        db_admin_email = College.query.filter_by(admin_email=admin_email).first()

        if db_aishe_code:
            return jsonify({"success": False, "field": "aishe_code", "message": "Already registered"})

        if not db_secret_key:
            return jsonify({"success": False, "field": "secret_key", "message": "Wrong secret OR Application not approved yet"})

        if db_admin_email:
            return jsonify({"success": False, "field": "admin_email", "message": "Admin email already registered"})

        encrypted_password = generate_password_hash(password)

        college = College(
            college_name = college_name,
            aishe_code   = aishe_code,
            secret_key   = secret_key,
            district     = district,
            college_type = college_type,
            admin_email  = admin_email,
            admin_phone  = admin_phone,
            admin_name   = admin_name,
            password     = encrypted_password
        )

        try:
            db.session.add(college)
            db.session.commit()

            db_secret_key.is_used = True
            db.session.commit()

            return jsonify({"success": True})

        except Exception as e:
            db.session.rollback()
            return jsonify({"success": False})


def send_verification_email(student):
    """Generate a fresh verification token, store it, and email the student.

    Invalidates any existing unused tokens for this student first.
    Raises on failure — caller is responsible for user-facing messages.
    """
    # Invalidate any existing unused tokens for this student
    EmailVerifications.query.filter_by(
        student_id=student.student_id, is_used=False
    ).delete()

    verification_token = str(uuid.uuid4())
    expiry = datetime.utcnow() + timedelta(minutes=5)

    emailVerification = EmailVerifications(
        student_id = student.student_id,
        token      = verification_token,
        expires_at = expiry,
        is_used    = False
    )
    db.session.add(emailVerification)
    # NOTE: caller must call db.session.commit() after this function returns

    verify_link = url_for('auth.verify', token=verification_token, _external=True)
    full_name   = student.full_name
    email       = student.email

    html_body = f'''<!DOCTYPE html>
<html xmlns="http://www.w3.org/1999/xhtml">
<head>
<meta charset="UTF-8"/>
<meta name="viewport" content="width=device-width, initial-scale=1.0"/>
<title>Verify Your Email</title>
</head>
<body style="margin:0; padding:0; background-color:#f7f4ef; font-family:'Inter',Arial,sans-serif;">
<table width="100%" cellpadding="0" cellspacing="0" border="0" role="presentation" style="background-color:#f7f4ef;">
<tr>
<td align="center" style="padding:40px 20px;">
<table width="100%" cellpadding="0" cellspacing="0" border="0" role="presentation" style="max-width:600px; margin:0 auto;">
<tr>
<td style="background:#0A1628; padding:24px 32px; border-radius:16px 16px 0 0; text-align:center;">
<span style="color:#FF6B00; font-size:28px;">&#x1F393;</span>
<h1 style="margin:8px 0 0 0; font-family:'Outfit','Inter',sans-serif; font-weight:800; font-size:26px; color:#ffffff; letter-spacing:-0.5px;">ScholarSetu</h1>
<p style="margin:4px 0 0 0; font-size:13px; color:rgba(255,255,255,0.6); letter-spacing:0.5px;">MAHARASHTRA SCHOLARSHIP GUIDANCE PLATFORM</p>
</td>
</tr>
<tr>
<td style="background:#ffffff; padding:40px 32px; border-left:1px solid #e5e2dc; border-right:1px solid #e5e2dc;">
<p style="font-size:17px; color:#1a1a1a; margin:0 0 6px 0; font-weight:600;">Hello {full_name} &#x1F44B;,</p>
<p style="font-size:15px; color:#6b7280; line-height:1.7; margin:0 0 28px 0;">Welcome to your college's scholarship dashboard! Before we unlock everything, please confirm that this email belongs to you.</p>
<div style="text-align:center; margin:36px 0;">
<a href="{verify_link}" style="display:inline-block; background:linear-gradient(135deg,#FF6B00,#ff8533); color:#ffffff; padding:16px 36px; text-decoration:none; border-radius:10px; font-family:'Outfit','Inter',sans-serif; font-weight:700; font-size:15px; letter-spacing:0.3px;">&#x2713; Verify My Email Address</a>
</div>
<p style="font-size:13px; color:#9ca3af; text-align:center; margin:0 0 8px 0;">Or copy-paste this link into your browser:</p>
<p style="font-size:13px; color:#FF6B00; text-align:center; word-break:break-all; margin:0 0 32px 0;">{verify_link}</p>
<div style="background:#fef3c7; border-left:4px solid #f59e0b; padding:14px 18px; border-radius:8px;">
<p style="margin:0; font-size:13px; color:#92400e; font-weight:500;">&#x23F0; This verification link expires in <strong>5 minutes</strong>. If it expires, you'll need to register again.</p>
</div>
</td>
</tr>
<tr>
<td style="background:#f7f4ef; padding:24px 32px; border:1px solid #e5e2dc; border-top:none; border-radius:0 0 16px 16px; text-align:center;">
<p style="font-size:11px; color:#9ca3af; margin:0 0 8px 0;">This is an automated email from <strong>ScholarSetu</strong> — Maharashtra Scholarship Guidance Platform.</p>
<p style="font-size:11px; color:#d1d5db; margin:0;">&#x1F4CD; Maharashtra, India &nbsp;&bull;&nbsp; &#x1F4E7; reply to this email &nbsp;&bull;&nbsp; &copy; 2026 ScholarSetu</p>
</td>
</tr>
</table>
</td>
</tr>
</table>
</body>
</html>'''

    text_body = f"""ScholarSetu — Verify Your Email
Hello {full_name},

Welcome to your college's scholarship dashboard! Please verify your email to activate your account.

Verify Link: {verify_link}

This link expires in 5 minutes.
If you did not create a ScholarSetu account, please ignore this email.
---
© 2026 ScholarSetu · Maharashtra Scholarship Guidance Platform"""

    message = Message(
        subject   = "Verify Your Email — ScholarSetu Account",
        sender    = (current_app.config['MAIL_SENDER_NAME'], current_app.config['MAIL_SENDER_EMAIL']),
        recipients = [email],
        html      = html_body,
        body      = text_body
    )
    mail.send(message)


@auth_bp.route("/resend-verification", methods=["POST"])
def resend_verification():
    email = request.form.get("email", "").strip().lower()
    if not email:
        flash("Please enter your email address.", "error")
        return redirect(url_for('auth.login') + "?error=pending&tab=student")

    student = Students.query.filter_by(email=email).first()

    # Always show a neutral message to prevent email enumeration
    if not student or student.is_verified:
        flash("If that email exists and is unverified, we've sent a new link.", "info")
        return redirect(url_for('auth.login') + "?tab=student")

    try:
        send_verification_email(student)
        db.session.commit()
        flash("Verification email sent! Please check your inbox.", "success")
    except Exception as e:
        current_app.logger.error(f"Resend verification failed for {email}: {e}")
        db.session.rollback()
        flash("Failed to send email. Please try again later.", "error")

    return redirect(url_for('auth.login') + "?tab=student")


@auth_bp.route("/register_student", methods=["POST"])
@limiter.limit("10 per minute")
def register_student():
    if request.method=="POST":
        data=request.get_json()

        full_name=data.get('full_name')
        email=data.get('email')
        password=data.get('password')
        prn=data.get('prn')
        contact_number=data.get('contact_number')
        department=data.get('department')
        year=data.get('year')
        token=data.get('token')

        # Normalize contact_number — strip non-digits, handle +91 prefix, store as 10-digit string
        contact_digits = ''.join(filter(str.isdigit, contact_number or ''))
        if len(contact_digits) == 12 and contact_digits.startswith('91'):
            contact_digits = contact_digits[2:]
        if len(contact_digits) != 10 or contact_digits[0] not in '6789':
            return jsonify({"success": False, "field": "contact_number", "message": "Enter a valid 10-digit Indian mobile number"})
        contact_number = contact_digits  # clean 10-digit value used for uniqueness check and storage

        db_inviteToken=InviteTokens.query.filter_by(token=token, is_active=True).first()

        if db_inviteToken:
            # Check PRN uniqueness within this college
            existing_prn = Students.query.filter_by(college_id=db_inviteToken.college_id,prn=prn).first()

            if existing_prn:
                return jsonify({"success": False, "field": "prn", "message": "PRN already registered"})

            # Check contact_number uniqueness within this college
            existing_contact = Students.query.filter_by(college_id=db_inviteToken.college_id, contact_number=contact_number).first()

            if existing_contact:
                return jsonify({"success": False, "field": "contact_number", "message": "Contact number already registered"})

            # Check email uniqueness globally 
            # We don’t check college_id for email because email is treated as a globally unique identifier across the system,
            # unlike PRN which is unique only within a specific college.
            existing_email = Students.query.filter_by(email=email).first()

            if existing_email:
                return jsonify({"success": False, "field": "email", "message": "Email already registered"})

        else:
            return jsonify({"success": False, "field": "token", "message": "Invalid or expired invite link"})

        encrypted_password = generate_password_hash(password)

        student = Students(
            college_id     = db_inviteToken.college_id,
            full_name      = full_name,
            email          = email,
            password       = encrypted_password,
            prn            = prn,
            contact_number = contact_number,
            department     = department,
            year           = year,
            is_verified    = False
        )

        try:
            db.session.add(student)
            db.session.flush()  # assigns student.student_id without committing yet
            db.session.commit()  # commit student record

        except Exception as e:
            db.session.rollback()
            return jsonify({"success": False})

        try:
            send_verification_email(student)
            db.session.commit()  # commit the new EmailVerifications row
        except Exception as e:
            current_app.logger.error(f"Verification email failed for {email}: {e}")
            # Student was created — don't rollback student, just log the mail error

        return jsonify({"success": True})
        

@auth_bp.route("/forgot_password", methods=["GET", "POST"])
@limiter.limit("5 per minute")
def forgot_password():
    if request.method=="GET":
        return render_template("forgot_password.html")

    if request.method=="POST":
        data=request.get_json()

        email=data.get("email")

        # Server-side rate limit check
        if email in _reset_rate_limit:
            last_request = _reset_rate_limit[email]
            elapsed = (datetime.utcnow() - last_request).total_seconds()
            if elapsed < RESET_COOLDOWN_SECONDS:
                wait_time = int(RESET_COOLDOWN_SECONDS - elapsed)
                return jsonify({
                    "success": False,
                    "message": f"Please wait {wait_time} seconds before requesting another reset link."
                })

        db_college= College.query.filter_by(admin_email=email).first()

        if db_college:
            # Invalidate previous unused tokens for this email
            old_tokens = PasswordResets.query.filter_by(email=email, is_used=False).all()
            for old in old_tokens:
                old.is_used = True
            db.session.commit()

            token=secrets.token_urlsafe(36)
            expires_at=datetime.utcnow() + timedelta(minutes=15)

            passwordResets=PasswordResets(
                email= email,
                user_type= 'admin',
                token= token,
                expires_at= expires_at,
                is_used= False
            )

            try:
                db.session.add(passwordResets)
                db.session.commit()

            except Exception as e:
                db.session.rollback()
                return jsonify({"success": False, "message": "Server error. Please try again."})

            reset_link = url_for('auth.reset_password_page', token=token, _external=True)

            html_body = f'''<!DOCTYPE html>
<html xmlns="http://www.w3.org/1999/xhtml">
<head><meta charset="UTF-8"/><meta name="viewport" content="width=device-width,initial-scale=1.0"/><title>Reset Password</title></head>
<body style="margin:0;padding:0;background-color:#f7f4ef;font-family:'Inter',Arial,sans-serif;">
<table width="100%" cellpadding="0" cellspacing="0" border="0" role="presentation" style="background-color:#f7f4ef;"><tr><td align="center" style="padding:40px 20px;">
<table width="100%" cellpadding="0" cellspacing="0" border="0" role="presentation" style="max-width:600px;margin:0 auto;">
<tr><td style="background:#0A1628;padding:24px 32px;border-radius:16px 16px 0 0;text-align:center;">
<span style="color:#FF6B00;font-size:28px;">&#x1F393;</span>
<h1 style="margin:8px 0 0 0;font-family:'Outfit','Inter',sans-serif;font-weight:800;font-size:26px;color:#ffffff;">ScholarSetu</h1>
<p style="margin:4px 0 0 0;font-size:13px;color:rgba(255,255,255,0.6);letter-spacing:0.5px;">COLLEGE ADMIN PASSWORD RESET</p></td></tr>
<tr><td style="background:#ffffff;padding:40px 32px;border-left:1px solid #e5e2dc;border-right:1px solid #e5e2dc;">
<p style="font-size:17px;color:#1a1a1a;margin:0 0 6px 0;font-weight:600;">Hello College Admin,</p>
<p style="font-size:15px;color:#6b7280;line-height:1.7;margin:0 0 28px 0;">We received a request to reset the password for your college's ScholarSetu admin account.</p>
<div style="text-align:center;margin:36px 0;">
<a href="{reset_link}" style="display:inline-block;background:linear-gradient(135deg,#0A1628,#1a3a6b);color:#ffffff;padding:16px 36px;text-decoration:none;border-radius:10px;font-family:'Outfit','Inter',sans-serif;font-weight:700;font-size:15px;">&#x1F511; Reset Admin Password</a></div>
<p style="font-size:13px;color:#9ca3af;text-align:center;margin:0 0 8px 0;">If button doesn't work:</p>
<p style="font-size:13px;color:#0A1628;text-align:center;word-break:break-all;margin:0 0 24px 0;">{reset_link}</p>
<div style="background:#fee2e2;border-left:4px solid #ef4444;padding:14px 18px;border-radius:8px;">
<p style="margin:0;font-size:13px;color:#991b1b;font-weight:500;">&#x26A0;&#xFE0F; This link expires in 15 minutes. If you didn't request this, contact support immediately.</p></div>
</td></tr>
<tr><td style="background:#f7f4ef;padding:24px 32px;border:1px solid #e5e2dc;border-top:none;border-radius:0 0 16px 16px;text-align:center;">
<p style="font-size:11px;color:#9ca3af;margin:0 0 8px 0;">Automated email from <strong>ScholarSetu</strong> — Maharashtra Scholarship Guidance Platform.</p>
<p style="font-size:11px;color:#d1d5db;margin:0;">&#x1F4CD; Maharashtra, India &nbsp;&bull;&nbsp; &copy; 2026 ScholarSetu</p></td></tr>
</table></td></tr></table></body></html>'''

            text_body = f"""ScholarSetu — Reset Admin Password
Hello,

Reset link: {reset_link}
Expires in 15 minutes.
If you didn't request this, please ignore.
---
© 2026 ScholarSetu"""

            message = Message(
                subject = "Reset Your Admin Password — ScholarSetu",
                sender = (current_app.config['MAIL_SENDER_NAME'], current_app.config['MAIL_SENDER_EMAIL']),
                recipients = [email],
                html = html_body,
                body = text_body
            )
            mail.send(message)

            _reset_rate_limit[email] = datetime.utcnow()
            return jsonify({"success": True, "message": "If an account exists with that email, a reset link has been sent."})

        db_student= Students.query.filter_by(email=email).first()

        if db_student:
            # Invalidate previous unused tokens for this email
            old_tokens = PasswordResets.query.filter_by(email=email, is_used=False).all()
            for old in old_tokens:
                old.is_used = True
            db.session.commit()

            token=secrets.token_urlsafe(36)
            expires_at=datetime.utcnow() + timedelta(minutes=15)

            passwordResets=PasswordResets(
                email= email,
                user_type= 'student',
                token= token,
                expires_at= expires_at,
                is_used= False
            )

            try:
                db.session.add(passwordResets)
                db.session.commit()

            except Exception as e:
                db.session.rollback()
                return jsonify({"success": False, "message": "Server error. Please try again."})

            reset_link = url_for('auth.reset_password_page', token=token, _external=True)

            html_body = f'''<!DOCTYPE html>
<html xmlns="http://www.w3.org/1999/xhtml">
<head><meta charset="UTF-8"/><meta name="viewport" content="width=device-width,initial-scale=1.0"/><title>Reset Password</title></head>
<body style="margin:0;padding:0;background-color:#f7f4ef;font-family:'Inter',Arial,sans-serif;">
<table width="100%" cellpadding="0" cellspacing="0" border="0" role="presentation" style="background-color:#f7f4ef;"><tr><td align="center" style="padding:40px 20px;">
<table width="100%" cellpadding="0" cellspacing="0" border="0" role="presentation" style="max-width:600px;margin:0 auto;">
<tr><td style="background:#0A1628;padding:24px 32px;border-radius:16px 16px 0 0;text-align:center;">
<span style="color:#1DB954;font-size:28px;">&#x1F393;</span>
<h1 style="margin:8px 0 0 0;font-family:'Outfit','Inter',sans-serif;font-weight:800;font-size:26px;color:#ffffff;">ScholarSetu</h1>
<p style="margin:4px 0 0 0;font-size:13px;color:rgba(255,255,255,0.6);letter-spacing:0.5px;">STUDENT PASSWORD RESET</p></td></tr>
<tr><td style="background:#ffffff;padding:40px 32px;border-left:1px solid #e5e2dc;border-right:1px solid #e5e2dc;">
<p style="font-size:17px;color:#1a1a1a;margin:0 0 6px 0;font-weight:600;">Hello,</p>
<p style="font-size:15px;color:#6b7280;line-height:1.7;margin:0 0 28px 0;">We received a request to reset the password for your ScholarSetu student account.</p>
<div style="text-align:center;margin:36px 0;">
<a href="{reset_link}" style="display:inline-block;background:linear-gradient(135deg,#1DB954,#17a349);color:#ffffff;padding:16px 36px;text-decoration:none;border-radius:10px;font-family:'Outfit','Inter',sans-serif;font-weight:700;font-size:15px;">&#x1F511; Reset My Password</a></div>
<p style="font-size:13px;color:#9ca3af;text-align:center;margin:0 0 8px 0;">If button doesn't work:</p>
<p style="font-size:13px;color:#1DB954;text-align:center;word-break:break-all;margin:0 0 24px 0;">{reset_link}</p>
<div style="background:#fee2e2;border-left:4px solid #ef4444;padding:14px 18px;border-radius:8px;">
<p style="margin:0;font-size:13px;color:#991b1b;font-weight:500;">&#x26A0;&#xFE0F; This link expires in 15 minutes. If you didn't request this, please ignore this email.</p></div>
</td></tr>
<tr><td style="background:#f7f4ef;padding:24px 32px;border:1px solid #e5e2dc;border-top:none;border-radius:0 0 16px 16px;text-align:center;">
<p style="font-size:11px;color:#9ca3af;margin:0 0 8px 0;">Automated email from <strong>ScholarSetu</strong> — Maharashtra Scholarship Guidance Platform.</p>
<p style="font-size:11px;color:#d1d5db;margin:0;">&#x1F4CD; Maharashtra, India &nbsp;&bull;&nbsp; &copy; 2026 ScholarSetu</p></td></tr>
</table></td></tr></table></body></html>'''

            text_body = f"""ScholarSetu — Reset Student Password
Hello,

Reset link: {reset_link}
Expires in 15 minutes.
If you didn't request this, please ignore.
---
© 2026 ScholarSetu"""

            message = Message(
                subject = "Reset Your Password — ScholarSetu",
                sender = (current_app.config['MAIL_SENDER_NAME'], current_app.config['MAIL_SENDER_EMAIL']),
                recipients = [email],
                html = html_body,
                body = text_body
            )
            mail.send(message)

            _reset_rate_limit[email] = datetime.utcnow()
            return jsonify({"success": True, "message": "If an account exists with that email, a reset link has been sent."})

        return jsonify({"success": True, "message": "If an account exists with that email, a reset link has been sent."})


@auth_bp.route("/reset/<token>", methods=["GET"])
def reset_password_page(token):
    db_reset = PasswordResets.query.filter_by(token=token).first()

    if not db_reset:
        return redirect(url_for('auth.login') + '?error=invalid_reset')

    if db_reset.is_used:
        return redirect(url_for('auth.login') + '?error=used_reset')

    if datetime.utcnow() > db_reset.expires_at:
        return redirect(url_for('auth.login') + '?error=expired_reset')

    return render_template("forgot_password.html", valid_token=token)

@auth_bp.route("/reset_password", methods=["POST"])
def reset_password():
    if request.method=="POST":
        data=request.get_json()

        token=data.get("token")
        new_password=data.get("new_password")

        db_passwordReset= PasswordResets.query.filter_by(token=token).first()

        if db_passwordReset:
            if datetime.utcnow() > db_passwordReset.expires_at:
                return jsonify({"success":False, "error":"expired"})

            if db_passwordReset.is_used==True:
                return jsonify({"success":False, "error":"invalid"})

            if db_passwordReset.user_type == 'admin':
                db_college=College.query.filter_by(admin_email=db_passwordReset.email).first()
                if db_college:
                    encrypted_password = generate_password_hash(new_password)
                    db_college.password = encrypted_password
                    try:
                        db_passwordReset.is_used=True
                        db.session.commit()
                        return jsonify({"success":True})
                    except Exception as e:
                        db.session.rollback()
                        return jsonify({"success":False})

            elif db_passwordReset.user_type == 'student':
                db_student=Students.query.filter_by(email=db_passwordReset.email).first()
                if db_student:
                    encrypted_password = generate_password_hash(new_password)
                    db_student.password = encrypted_password
                    try:
                        db_passwordReset.is_used=True
                        db.session.commit()
                        return jsonify({"success":True})
                    except Exception as e:
                        db.session.rollback()
                        return jsonify({"success":False})

        return jsonify({"success":False})




@auth_bp.route("/join/<token>")
def join(token):
    # Query using the token string field, not token_id
    invite = InviteTokens.query.filter_by(token=token, is_active=True).first()

    # Invalid or expired token — show error, hide form
    if not invite:
        return render_template("join.html", invalid=True)

    # Valid token — fetch college name and pass to template
    db_college = College.query.filter_by(college_id=invite.college_id).first()

    return render_template("join.html", invalid=False, college_name=db_college.college_name, token=token)

@auth_bp.route("/verify/<token>", methods=["GET"])
def verify(token):
        db_emailVerification=EmailVerifications.query.filter_by(token=token).first()

        if not db_emailVerification or db_emailVerification.is_used==True:
            return redirect(url_for('auth.login') + '?error=1')

        if datetime.utcnow() > db_emailVerification.expires_at:
            return redirect(url_for('auth.login') + '?error=expired') 

        student_id=db_emailVerification.student_id
        db_student=Students.query.filter_by(student_id=student_id).first()

        try:
            db_student.is_verified=True
            db_emailVerification.is_used=True
            db.session.commit()

            return redirect(url_for('auth.login'))  
        
        except Exception as e:
            db.session.rollback()
            return jsonify({"success":False})


@auth_bp.route("/important-documents")
def important_documents():
    if session.get('role') != 'student':
        return redirect(url_for('auth.login'))
    return render_template("important_documents.html")


@auth_bp.route("/docs/<filename>")
def serve_doc(filename):
    from werkzeug.utils import safe_join, secure_filename
    if session.get('role') != 'student':
        return redirect(url_for('auth.login'))
    safe_name = secure_filename(filename)
    if not safe_name or not safe_name.lower().endswith('.pdf'):
        abort(400)
    try:
        filepath = safe_join(current_app.static_folder, 'docs', safe_name)
    except Exception:
        abort(400)
    if not os.path.isfile(filepath):
        abort(404)
    return send_file(filepath, mimetype='application/pdf')