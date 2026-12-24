from app.utils import get_academic_year
from flask_mail import Message
from app.models import Students
from datetime import datetime, timedelta
from time import perf_counter
import hashlib
from flask import jsonify
from app.extensions import db, mail
from app.models import InviteTokens, Notices, Queries, QueryReplies, StudentScholarshipData, NoticeReads
from flask import abort
from app.models import College
from flask import render_template
from flask import request
from flask import Blueprint
from flask import session
from flask import redirect
from flask import url_for
from flask import make_response
import uuid 
from sqlalchemy import or_
from sqlalchemy.exc import IntegrityError
import openpyxl
import json as _json
from io import BytesIO
from flask import send_file
from flask import current_app
from app.models import GoogleSheets, SheetGenerationRequests, SheetInvitations
from app.services.google_sheets import (
    batch_update_spreadsheet,
    create_spreadsheet,
    get_gspread_client,
    GoogleSheetsAuthorizationError,
    verify_protected_range_additions
)
from app.services.sheet_invitations import enqueue_sheet_invitations

admin_bp=Blueprint('admin', __name__, url_prefix='/admin')

# Admin dashboard

@admin_bp.route("/dashboard")
def dashboard():
    if 'user_id' not in session or session.get('role') != 'admin':
        session.clear() # wipe any partial/wrong session
        return redirect(url_for('auth.login'))

    college = College.query.filter_by(college_id=session['user_id']).first()
    
    # Handle invalid or missing college safely
    if not college:
        session.clear()
        return redirect(url_for('auth.login'))
    if not college.status:
        session.clear()
        return redirect(url_for('auth.login') + '?error=college_inactive')

    initials = "NA"
    if college.college_name:
        words = [w for w in college.college_name.replace('.', ' ').split() if w]
        if words:
            if len(words) == 1:
                initials = words[0][:2].upper()
            elif words[0].isupper() and len(words[0]) >= 2:
                initials = words[0][:2].upper()
            else:
                initials = (words[0][0] + words[1][0]).upper()

    admin_display_name = college.admin_name if hasattr(college, 'admin_name') else college.admin_email.split('@')[0].replace('.', ' ').title()
    admin_display_email = college.admin_email
    admin_role_label = "College Administrator"

    departments = sorted({
        row[0].strip() for row in db.session.query(Students.department)
        .filter_by(college_id=college.college_id)
        .distinct()
        .order_by(Students.department)
        .all()
        if isinstance(row[0], str) and row[0].strip()
    })

    response = make_response(render_template(
        "admin_dashboard.html", college=college, initials=initials,
        admin_name=admin_display_name, admin_email=admin_display_email,
        admin_role=admin_role_label, departments=departments
    ))
    response.headers['Cache-Control'] = 'no-store, no-cache, must-revalidate, max-age=0'
    response.headers['Pragma']        = 'no-cache'
    response.headers['Expires']       = '0'
    return response

# Generate token (Generate by admin)

@admin_bp.route("/generate_token", methods=["GET", "POST"])
def generate_token():
    if request.method=="POST":
        if 'user_id' not in session or session["role"]!="admin":
            return abort(401)

        existing=InviteTokens.query.filter_by(college_id=session['user_id'], is_active=True).first()

        if existing:
            existing.is_active=False
            db.session.commit()

        token=str(uuid.uuid4())

        new_token=InviteTokens(
            college_id=session['user_id'],
            token=token,
            is_active=True
        )

        try:
            db.session.add(new_token)
            db.session.commit()
            return jsonify({"success": True, "token": token})

        except Exception as e:
            db.session.rollback()
            return jsonify({"success": False})

# Get Token (This code is define for get the real token show in generate token field for the perticular college)

@admin_bp.route("/get_token")
def get_token():
    if 'user_id' not in session or session.get('role') != 'admin':
        return abort(401)

    inviteToken=InviteTokens.query.filter_by(college_id=session['user_id'], is_active=True).first()

    if inviteToken:
        token=inviteToken.token
        createdAt=inviteToken.created_at

        student_count = Students.query.filter_by(college_id=session['user_id']).count()

        return jsonify({"success":True, "token":token, "created_at":str(createdAt), "student_count":student_count})

    return jsonify({"success":False})

@admin_bp.route("/post_notice", methods=["POST"])
def post_notice():
    if request.method=="POST":

        if 'user_id' not in session or session["role"]!="admin":
            return abort(401)

        data=request.get_json()

        title=data.get("title")
        content=data.get("content")
        notice_type =data.get("type")
        deadline_date=data.get("deadline_date")

        parsed_deadline = None
        if deadline_date:
            parsed_deadline = datetime.strptime(deadline_date, "%Y-%m-%d")

        db_college=College.query.filter_by(college_id=session["user_id"]).first()

        if db_college:

            notice=Notices(
                college_id=session["user_id"],
                title= title,
                content= content,
                type= notice_type ,
                deadline_date= parsed_deadline,
                academic_year=get_academic_year()
            )

            try:
                db.session.add(notice)
                db.session.commit()

                if notice_type =="high":
                    db_student=Students.query.filter_by(college_id=session["user_id"]).all()

                    emails = [s.email for s in db_student]

                    current_college_name = db_college.college_name

                    html_body = f'''<!DOCTYPE html>
<html xmlns="http://www.w3.org/1999/xhtml">
<head><meta charset="UTF-8"/><meta name="viewport" content="width=device-width,initial-scale=1.0"/><title>{title}</title></head>
<body style="margin:0;padding:0;background-color:#f7f4ef;font-family:'Inter',Arial,sans-serif;">
<table width="100%" cellpadding="0" cellspacing="0" border="0" role="presentation" style="background-color:#f7f4ef;"><tr><td align="center" style="padding:40px 20px;">
<table width="100%" cellpadding="0" cellspacing="0" border="0" role="presentation" style="max-width:600px;margin:0 auto;">
<tr><td style="background:linear-gradient(135deg,#e07b00,#FF6B00);padding:24px 32px;border-radius:16px 16px 0 0;text-align:center;">
<span style="color:#ffffff;font-size:28px;">&#x1F4E2;</span>
<h1 style="margin:8px 0 0 0;font-family:'Outfit','Inter',sans-serif;font-weight:800;font-size:22px;color:#ffffff;">HIGH PRIORITY NOTICE</h1>
<p style="margin:4px 0 0 0;font-size:13px;color:rgba(255,255,255,0.85);">From Your College on ScholarSetu</p></td></tr>
<tr><td style="background:#ffffff;padding:40px 32px;border-left:1px solid #e5e2dc;border-right:1px solid #e5e2dc;">
<h2 style="font-family:'Outfit','Inter',sans-serif;font-size:22px;color:#0A1628;margin:0 0 12px 0;font-weight:700;">{title}</h2>
<div style="background:#fffbeb;border-left:4px solid #f59e0b;padding:18px 20px;border-radius:8px;margin-bottom:24px;">
<p style="font-size:15px;line-height:1.7;margin:0;color:#374151;">{content}</p></div>
<p style="font-size:13px;color:#6b7280;margin:0;">Login to your Student Dashboard at ScholarSetu for more details and attachments.</p></td></tr>
<tr><td style="background:#f7f4ef;padding:24px 32px;border:1px solid #e5e2dc;border-top:none;border-radius:0 0 16px 16px;text-align:center;">
<p style="font-size:11px;color:#9ca3af;margin:0 0 8px 0;">Notice from <strong>ScholarSetu</strong> &middot; {current_college_name or 'Your College'}</p>
<p style="font-size:11px;color:#d1d5db;margin:0;">&#x1F4CD; Maharashtra, India &nbsp;&bull;&nbsp; &copy; 2026 ScholarSetu</p></td></tr>
</table></td></tr></table></body></html>'''

                    message = Message(
                        subject=title,
                        sender=(current_app.config['MAIL_SENDER_NAME'], current_app.config['MAIL_SENDER_EMAIL']),
                        recipients=[current_app.config['MAIL_SENDER_EMAIL']],
                        bcc=emails,
                        html=html_body
                    )
                    mail.send(message)

                return jsonify({"success":True})
                
            except Exception as e:
                db.session.rollback()
                return jsonify({"success":False})
        
        return jsonify({"success":False})

@admin_bp.route("/get_notices")
def get_notices():
    if 'user_id' not in session or session["role"]!="admin":
        return abort(401)

    notices=Notices.query.filter_by(college_id=session["user_id"]).order_by(Notices.posted_at.desc()).all()

    data=[]

    total_students = Students.query.filter_by(
        college_id=session["user_id"],
        is_verified=True
    ).count()

    for notice in notices:
        read_count = NoticeReads.query.filter_by(notice_id=notice.notice_id).count()

        data.append({
            "notice_id": notice.notice_id,
            "title": notice.title,
            "content": notice.content,
            "type": notice.type,
            "deadline_date": str(notice.deadline_date) if notice.deadline_date else None,
            "posted_at": notice.posted_at.strftime("%d %b %Y") if notice.posted_at else None,
            "read_count": read_count,
            "total_students": total_students
        })

    return jsonify({"success": True, "notices": data})

@admin_bp.route("/get_students")
def get_students():
    if "user_id" not in session or session["role"]!="admin":
        return abort(401)

    db_students=Students.query.filter_by(college_id=session["user_id"]).order_by(Students.student_id.asc()).all()

    data=[]

    for student in db_students:
        scholarship = StudentScholarshipData.query.filter_by(
            student_id=student.student_id,
            college_id=session['user_id']
        ).first()

        extra = {}
        if scholarship and scholarship.extra_data:
            try:
                extra = _json.loads(scholarship.extra_data)
            except Exception:
                extra = {}

        data.append({
            "student_id": student.student_id,
            "full_name": student.full_name,
            "prn": student.prn,
            "email": student.email,
            "contact_number": student.contact_number,
            "department": student.department,
            "year": student.year,
            "is_verified": student.is_verified,
            "joined_at": datetime.strftime(student.joined_at, "%Y-%m-%d"),
            "extra_data": extra
        })

    return jsonify({"success":True, "students":data})
        
@admin_bp.route("/update_student", methods=["POST"])
def update_student():
    if request.method=="POST":
        if "user_id" not in session or session["role"]!="admin":
            return abort(401)

        data=request.get_json()
        student_id= data.get("student_id")

        db_student=Students.query.filter_by(college_id=session["user_id"], student_id=student_id).first()

        if db_student:
            try:
                import re

                # Validate email format
                new_email = data.get("email", db_student.email)
                email_pattern = r'^[^\s@]+@[^\s@]+\.[^\s@]+$'
                if not re.match(email_pattern, new_email):
                    return jsonify({"success": False, "field": "email", "message": "Invalid email format"})

                # Check email uniqueness if changed
                if new_email != db_student.email:
                    existing = Students.query.filter_by(email=new_email).first()
                    if existing:
                        return jsonify({"success": False, "field": "email", "message": "Email already in use"})

                # Validate contact — exactly 10 digits, starting with 6-9 (Indian mobile)
                new_contact = data.get("contact_number", db_student.contact_number)
                contact_digits = ''.join(filter(str.isdigit, new_contact or ''))
                if len(contact_digits) != 10:
                    return jsonify({"success": False, "field": "contact_number", "message": "Contact must be exactly 10 digits"})
                if not re.match(r'^[6-9]\d{9}$', contact_digits):
                    return jsonify({"success": False, "field": "contact_number", "message": "Mobile number must start with 6, 7, 8, or 9"})
                data['contact_number'] = contact_digits

                # Validate PRN — numeric only
                new_prn = data.get("prn", db_student.prn)
                if not new_prn.isdigit() or len(new_prn) < 10 or len(new_prn) > 16:
                    return jsonify({"success": False, "field": "prn", "message": "PRN must be 10-16 digits"})

                # Check PRN uniqueness within college if changed
                if new_prn != db_student.prn:
                    existing_prn = Students.query.filter_by(college_id=session['user_id'], prn=new_prn).first()
                    if existing_prn:
                        return jsonify({"success": False, "field": "prn", "message": "PRN already exists in this college"})

                db_student.full_name= data.get("full_name", db_student.full_name)
                db_student.prn= data.get("prn", db_student.prn)
                db_student.email= data.get("email", db_student.email)
                db_student.contact_number= data.get("contact_number", db_student.contact_number)
                db_student.department= data.get("department", db_student.department)
                db_student.year= data.get("year", db_student.year)

                extra_data = data.get("extra_data")  # dict or None
                if extra_data is not None:
                    record = StudentScholarshipData.query.filter_by(
                        student_id=student_id,
                        college_id=session['user_id']
                    ).first()
                    if record:
                        old = _json.loads(record.extra_data) if record.extra_data else {}
                        old.update(extra_data)
                        record.extra_data = _json.dumps(old)

                db.session.commit()

                return jsonify({"success":True})

            except Exception as e:
                db.session.rollback()
                
        return jsonify({"success":False}) 

@admin_bp.route("/get_queries")
def get_queries():
    if "user_id" not in session or session["role"]!="admin":
        return abort(401)

    db_queries = Queries.query.filter_by(college_id=session["user_id"]).order_by(Queries.posted_at.desc()).all()

    queries = []

    for query in db_queries:
        db_student = Students.query.filter_by(student_id=query.student_id).first()

        # Safe defaults if student was deleted
        student_name = db_student.full_name if db_student else "[Deleted Student]"
        student_email = db_student.email if db_student else ""
        student_dept = db_student.department if db_student else ""

        db_queryReplies = QueryReplies.query.filter_by(query_id=query.query_id).order_by(QueryReplies.replied_at.asc()).all()

        queryReplies = []

        for reply in db_queryReplies:
            if reply.is_admin:
                responder_name = "Admin"
                responder_email = ""
            else:
                responder = Students.query.filter_by(student_id=reply.responder_id).first()
                responder_name = responder.full_name if responder else "[Deleted Student]"
                responder_email = responder.email if responder else ""

            queryReplies.append({
                "reply_id":        reply.reply_id,
                "is_admin":        reply.is_admin,
                "reply_text":      reply.reply_text,
                "replied_at":      str(reply.replied_at),
                "responder_name":  responder_name,
                "responder_email": responder_email
            })

        queries.append({
            "query_id": query.query_id,
            "question_text": query.question_text,
            "replies": queryReplies,
            "is_answered": query.is_answered,
            "posted_at": str(query.posted_at),
            "student_name": student_name,
            "student_email": student_email,
            "department": student_dept
        })

    return jsonify({"success": True, "questions": queries})

@admin_bp.route("/post_reply", methods=["POST"])
def post_reply():
    if "user_id" not in session or session["role"]!="admin":
        return abort(401)

    data=request.get_json()

    query_id=data.get("query_id")
    reply_text=data.get("reply_text")

    if not reply_text or len(reply_text.strip()) < 3:
        return jsonify({"success": False, "message": "Reply must be at least 3 characters"})

    if len(reply_text.strip()) > 1000:
        return jsonify({"success": False, "message": "Reply cannot exceed 1000 characters"})

    # Verify query belongs to admin's college
    query = Queries.query.filter_by(college_id=session["user_id"], query_id=query_id).first()
    if not query:
        return jsonify({"success": False, "message": "Query not found or access denied"})

    queryreply = QueryReplies(
        query_id=query_id, 
        responder_id=session['user_id'], 
        is_admin=True, 
        reply_text=reply_text.strip()
    )

    query.is_answered = True

    try:
        db.session.add(queryreply)
        db.session.commit()
        return jsonify({"success": True})
    except Exception as e:
        db.session.rollback()
        return jsonify({"success": False, "message": "Server error"})

def _sheet_invitation_summary(sheet_id):
    counts = {"pending": 0, "sending": 0, "sent": 0, "failed": 0}
    rows = db.session.query(
        SheetInvitations.status,
        db.func.count(SheetInvitations.invitation_id)
    ).filter_by(sheet_id=sheet_id).group_by(SheetInvitations.status).all()
    for status, count in rows:
        counts[status] = count
    pending = counts["pending"] + counts["sending"]
    return {
        "total": sum(counts.values()),
        "succeeded": counts["sent"],
        "sent": counts["sent"],
        "pending": pending,
        "failed": counts["failed"]
    }


@admin_bp.route("/generate_sheet", methods=["POST"])
def generate_sheet():
    if 'user_id' not in session or session.get('role') != 'admin':
        return abort(401)

    request_started = perf_counter()
    generation_request = None
    generation_reserved = False
    create_attempt_started = False
    create_outcome_uncertain = False
    spreadsheet_id = None
    shared_permission_attempts = []
    sheet_record_committed = False
    database_commit_attempted = False
    new_sheet = None
    client = None
    try:
        def timed_call(operation, callback, **context):
            started = perf_counter()
            current_app.logger.warning(
                "generate_sheet timing operation=%s status=start context=%s",
                operation,
                context
            )
            try:
                result = callback()
            except Exception as operation_error:
                current_app.logger.warning(
                    "generate_sheet timing operation=%s status=error duration_ms=%.1f context=%s error_type=%s",
                    operation,
                    (perf_counter() - started) * 1000,
                    context,
                    operation_error.__class__.__name__
                )
                raise
            duration_ms = (perf_counter() - started) * 1000
            log = current_app.logger.warning if duration_ms >= 1000 else current_app.logger.info
            log(
                "generate_sheet timing operation=%s status=ok duration_ms=%.1f context=%s",
                operation,
                duration_ms,
                context
            )
            return result

        def instrument_google_client(google_client):
            http_client = google_client.http_client
            original_request = http_client.request

            def timed_google_request(method, url, *args, **kwargs):
                url_path = str(url).split("?", 1)[0]
                if "/drive/v3/files" in url_path:
                    endpoint = (
                        "drive.file_permissions" if "/permissions" in url_path
                        else "drive.files"
                    )
                elif url_path.rstrip("/").endswith("/v4/spreadsheets"):
                    endpoint = "sheets.create"
                elif "/spreadsheets/" in url_path:
                    if ":batchUpdate" in url_path:
                        endpoint = "sheets.batch_update"
                    elif "/values/" in url_path:
                        endpoint = "sheets.values"
                    else:
                        endpoint = "sheets.spreadsheet_metadata"
                else:
                    endpoint = "google.other"

                api_started = perf_counter()
                current_app.logger.warning(
                    "generate_sheet timing api=%s method=%s status=start",
                    endpoint,
                    str(method).upper()
                )
                try:
                    response = original_request(method, url, *args, **kwargs)
                except Exception as api_error:
                    current_app.logger.warning(
                        "generate_sheet timing api=%s method=%s status=error duration_ms=%.1f error_type=%s",
                        endpoint,
                        str(method).upper(),
                        (perf_counter() - api_started) * 1000,
                        api_error.__class__.__name__
                    )
                    raise

                api_duration_ms = (perf_counter() - api_started) * 1000
                api_log = current_app.logger.warning if api_duration_ms >= 1000 else current_app.logger.info
                api_log(
                    "generate_sheet timing api=%s method=%s status=ok duration_ms=%.1f",
                    endpoint,
                    str(method).upper(),
                    api_duration_ms
                )
                return response

            http_client.request = timed_google_request

        def handle_existing_generation(existing):
            if existing.payload_hash != payload_hash:
                return jsonify({
                    "success": False,
                    "error": "This request key was already used with different sheet settings."
                }), 409

            if existing.status == "created":
                saved_sheet = db.session.get(GoogleSheets, existing.google_sheet_record_id)
                if not saved_sheet:
                    return jsonify({
                        "success": False,
                        "error": "The previous request completed, but its sheet record is unavailable."
                    }), 409
                return jsonify({
                    "success": True,
                    "sheet_created": True,
                    "already_created": True,
                    "url": saved_sheet.google_sheet_url,
                    "sheet_id": saved_sheet.google_sheet_id,
                    "columns": _json.loads(saved_sheet.columns_json or "[]"),
                    "request_key": request_key,
                    "invitations": _sheet_invitation_summary(saved_sheet.sheet_id)
                }), 200

            if existing.status == "creating":
                return jsonify({
                    "success": False,
                    "processing": True,
                    "request_key": request_key,
                    "message": "This sheet request is still processing. Retry with the same request key to check it."
                }), 202

            if existing.status == "uncertain":
                return jsonify({
                    "success": False,
                    "uncertain": True,
                    "request_key": request_key,
                    "error": "Google may have created the sheet, so this request was not repeated. Check the active sheets before starting a new request."
                }), 409

            if existing.status == "failed":
                claimed = SheetGenerationRequests.query.filter_by(
                    request_id=existing.request_id,
                    status="failed"
                ).update({
                    "status": "creating",
                    "error_message": None,
                    "updated_at": datetime.utcnow()
                }, synchronize_session=False)
                db.session.commit()
                if claimed == 1:
                    db.session.expire_all()
                    return None
                db.session.expire_all()
                latest = db.session.get(SheetGenerationRequests, existing.request_id)
                if latest:
                    return handle_existing_generation(latest)

            return jsonify({
                "success": False,
                "error": "The existing sheet request could not be resumed safely."
            }), 409

        data = request.get_json() or {}
        raw_sheet_name = data.get('sheet_name')
        if raw_sheet_name is not None and not isinstance(raw_sheet_name, str):
            return jsonify({"success": False, "error": "Spreadsheet name must be text."}), 400
        sheet_name = (raw_sheet_name or "").strip()
        if not sheet_name:
            return jsonify({"success": False, "error": "Spreadsheet name is required."}), 400
        if len(sheet_name) > 100:
            return jsonify({"success": False, "error": "Spreadsheet name must be 100 characters or fewer."}), 400

        custom_cols = data.get('cols') or []
        if not isinstance(custom_cols, list):
            return jsonify({"success": False, "error": "Custom columns must be a list."}), 400
        if any(not isinstance(col, str) for col in custom_cols):
            return jsonify({"success": False, "error": "Custom column names must be text."}), 400
        custom_cols = [col.strip() for col in custom_cols]
        if not custom_cols:
            custom_cols = ["Application ID", "Scheme Name", "Category", "Status"]

        normalized_cols = [col.casefold() for col in custom_cols]
        if any(not col or len(col) > 100 for col in custom_cols):
            return jsonify({"success": False, "error": "Custom column names must contain 1 to 100 characters."}), 400
        if len(set(normalized_cols)) != len(normalized_cols):
            return jsonify({"success": False, "error": "Custom column names must be unique."}), 400
        if any(col in {"prn", "full name", "email"} for col in normalized_cols):
            return jsonify({"success": False, "error": "PRN, Full Name and Email are reserved columns."}), 400

        try:
            request_key = str(uuid.UUID(str(data.get("request_key") or "")))
        except (ValueError, AttributeError, TypeError):
            return jsonify({"success": False, "error": "A valid sheet request key is required."}), 400

        department_scope = data.get('department_scope', 'all')
        department = str(data.get('department') or '').strip()
        if department_scope not in ('all', 'specific'):
            return jsonify({"success": False, "error": "Choose All Departments or Specific Department."}), 400
        if department_scope == 'specific' and not department:
            return jsonify({"success": False, "error": "Choose a department."}), 400

        students_query = Students.query.filter_by(college_id=session['user_id'])
        if department_scope == 'specific':
            # Apply the department boundary in SQL so students outside this
            # college-scoped selection are never loaded for sheet generation.
            students_query = students_query.filter(
                db.func.trim(Students.department) == department
            )
        students = timed_call(
            "load_students",
            lambda: students_query.order_by(Students.student_id.asc()).all(),
            department_scope=department_scope
        )

        if not students:
            message = (
                "No students found in the selected department."
                if department_scope == 'specific'
                else "No students found in this college. Cannot create an empty sheet."
            )
            return jsonify({"success": False, "error": message}), 400

        college = timed_call(
            "load_college",
            lambda: College.query.filter_by(college_id=session['user_id']).first()
        )
        college_name = college.college_name if college else "College"
        admin_email = (college.admin_email or "").strip() if college else ""
        if not admin_email:
            return jsonify({
                "success": False,
                "error": "College administrator email is not configured."
            }), 400

        request_payload = {
            "sheet_name": sheet_name,
            "columns": custom_cols,
            "department_scope": department_scope,
            "department": department if department_scope == "specific" else None
        }
        payload_hash = hashlib.sha256(
            _json.dumps(request_payload, sort_keys=True, ensure_ascii=False).encode("utf-8")
        ).hexdigest()
        generation_request = SheetGenerationRequests.query.filter_by(
            college_id=session["user_id"],
            request_key=request_key
        ).first()

        if generation_request:
            existing_response = handle_existing_generation(generation_request)
            if existing_response is not None:
                return existing_response
            generation_reserved = True
            generation_request = db.session.get(
                SheetGenerationRequests, generation_request.request_id
            )
        else:
            generation_request = SheetGenerationRequests(
                college_id=session["user_id"],
                request_key=request_key,
                payload_hash=payload_hash,
                sheet_title=sheet_name,
                status="creating"
            )
            db.session.add(generation_request)
            try:
                timed_call("reserve_sheet_request", db.session.commit)
                generation_reserved = True
            except IntegrityError:
                db.session.rollback()
                generation_request = SheetGenerationRequests.query.filter_by(
                    college_id=session["user_id"], request_key=request_key
                ).first()
                if not generation_request:
                    raise
                existing_response = handle_existing_generation(generation_request)
                if existing_response is not None:
                    return existing_response
                generation_reserved = True

        # Create through the Sheets API directly; the create response includes
        # worksheet metadata, so no follow-up metadata lookup is needed.
        client = timed_call("google_client_auth", get_gspread_client)
        instrument_google_client(client)
        create_attempt_started = True
        try:
            create_metadata = timed_call(
                "google_create_spreadsheet",
                lambda: create_spreadsheet(
                    client,
                    generation_request.sheet_title,
                    row_count=len(students) + 1,
                    column_count=len(custom_cols) + 2
                ),
                row_count=len(students) + 1,
                column_count=len(custom_cols) + 2
            )
        except Exception as create_error:
            response = getattr(create_error, "response", None)
            status_code = getattr(response, "status_code", None)
            if status_code is None:
                status_code = getattr(create_error, "code", None)
            create_outcome_uncertain = not (
                isinstance(status_code, int) and 400 <= status_code < 500
            )
            raise
        spreadsheet_id = create_metadata["spreadsheetId"]
        worksheet_id = create_metadata["sheets"][0]["properties"]["sheetId"]
        spreadsheet_url = create_metadata.get("spreadsheetUrl") or (
            f"https://docs.google.com/spreadsheets/d/{spreadsheet_id}/edit"
        )

        # Build headers
        fixed_headers = ["PRN", "FULL NAME"]
        all_headers = fixed_headers + custom_cols

        # Build all rows in one batch
        rows_to_write = [all_headers]
        for student in students:
            row = [student.prn, student.full_name] + [""] * len(custom_cols)
            rows_to_write.append(row)

        # Check existing Drive permissions so we avoid duplicate grants and
        # recognize the central spreadsheet owner email dynamically.
        existing_permissions = timed_call(
            "google_drive_list_initial_permissions",
            lambda: client.list_permissions(spreadsheet_id),
            sheet_id=spreadsheet_id
        )
        if not isinstance(existing_permissions, (list, tuple)):
            current_app.logger.warning(
                "Google returned an unexpected initial permission list for sheet id=%s",
                spreadsheet_id
            )
            existing_permissions = []
        owner_emails = set()
        existing_editor_emails = set()
        for permission in existing_permissions:
            if not isinstance(permission, dict) or permission.get("type") != "user":
                continue
            permission_email = str(permission.get("emailAddress") or "").strip().casefold()
            if not permission_email:
                continue
            role = permission.get("role")
            if role == "owner":
                owner_emails.add(permission_email)
                existing_editor_emails.add(permission_email)
            elif role == "writer":
                existing_editor_emails.add(permission_email)

        # Grant the authenticated college admin named Drive editor access BEFORE
        # adding protected ranges (Google Sheets API requires editors.users to
        # already have edit access to the spreadsheet).
        admin_email_key = admin_email.casefold()
        if admin_email_key not in existing_editor_emails:
            shared_permission_attempts.append(admin_email)
            timed_call(
                "google_drive_share_admin",
                lambda: client.insert_permission(
                    spreadsheet_id,
                    admin_email,
                    perm_type="user",
                    role="writer",
                    notify=False,
                    with_link=False
                ),
                college_id=session["user_id"]
            )
            existing_editor_emails.add(admin_email_key)

        allowed_protected_editor_emails = owner_emails | {admin_email_key}

        # Lock only the header and fixed identity columns. The spreadsheet owner
        # and authenticated college admin may edit them; students remain blocked
        # here while custom columns (column C onwards) stay unprotected.
        protection_requests = []
        for description, protected_range in (
            ("Header row locked", {
                "sheetId": worksheet_id,
                "startRowIndex": 0,
                "endRowIndex": 1
            }),
            ("PRN column locked", {
                "sheetId": worksheet_id,
                "startColumnIndex": 0,
                "endColumnIndex": 1
            }),
            ("Full Name column locked", {
                "sheetId": worksheet_id,
                "startColumnIndex": 1,
                "endColumnIndex": 2
            })
        ):
            protection_requests.append({
                "addProtectedRange": {
                    "protectedRange": {
                        "range": protected_range,
                        "description": description,
                        "warningOnly": False,
                        "editors": {
                            "users": [admin_email],
                            "groups": [],
                            "domainUsersCanEdit": False
                        }
                    }
                }
            })

        value_request = {
            "updateCells": {
                "start": {"sheetId": worksheet_id, "rowIndex": 0, "columnIndex": 0},
                "rows": [{
                    "values": [
                        {"userEnteredValue": {"stringValue": str(value or "")}}
                        for value in row
                    ]
                } for row in rows_to_write],
                "fields": "userEnteredValue"
            }
        }
        format_request = {
            "repeatCell": {
                "range": {
                    "sheetId": worksheet_id,
                    "startRowIndex": 0,
                    "endRowIndex": 1,
                    "startColumnIndex": 0,
                    "endColumnIndex": len(all_headers)
                },
                "cell": {
                    "userEnteredFormat": {
                        "backgroundColor": {"red": 0.976, "green": 0.451, "blue": 0.086},
                        "textFormat": {
                            "bold": True,
                            "foregroundColor": {"red": 1, "green": 1, "blue": 1}
                        }
                    }
                },
                "fields": "userEnteredFormat(backgroundColor,textFormat)"
            }
        }
        all_sheet_requests = [value_request, format_request] + protection_requests
        protected_range_ids = {}
        for batch_index, start in enumerate(range(0, len(all_sheet_requests), 500), start=1):
            request_batch = all_sheet_requests[start:start + 500]
            batch_response = timed_call(
                "google_sheet_setup_batch",
                lambda: batch_update_spreadsheet(client, spreadsheet_id, request_batch),
                batch_index=batch_index,
                request_count=len(request_batch),
                protected_range_count=len(protection_requests),
                student_count=len(students)
            )
            added_ids = timed_call(
                "verify_protected_range_batch",
                lambda: verify_protected_range_additions(
                    request_batch,
                    batch_response,
                    allowed_editor_emails=allowed_protected_editor_emails
                ),
                batch_index=batch_index,
                expected_protection_count=sum(
                    1 for item in request_batch if "addProtectedRange" in item
                )
            )
            protected_range_ids.update(added_ids)

        expected_descriptions = {
            item["addProtectedRange"]["protectedRange"]["description"]
            for item in protection_requests
        }
        if set(protected_range_ids) != expected_descriptions:
            raise RuntimeError("Google did not confirm every required protected range.")

        # Named writers are added only after all three required protections
        # have been confirmed. The unprotected custom columns remain editable.
        for student in students:
            student_email = student.email.strip()
            student_email_key = student_email.casefold()
            if student_email_key in existing_editor_emails:
                continue
            shared_permission_attempts.append(student_email)
            timed_call(
                "google_drive_share",
                lambda: client.insert_permission(
                    spreadsheet_id,
                    student_email,
                    perm_type="user",
                    role="writer",
                    notify=False,
                    with_link=False
                ),
                student_id=student.student_id
            )
            existing_editor_emails.add(student_email_key)

        # Save to DB using the validated custom spreadsheet name
        new_sheet = GoogleSheets(
            college_id=session['user_id'],
            google_sheet_url=spreadsheet_url,
            google_sheet_id=spreadsheet_id,
            custom_name=sheet_name,
            columns_json=_json.dumps(custom_cols),
            is_active=True
        )
        db.session.add(new_sheet)
        db.session.flush()
        invitation_rows = []
        for student in students:
            student_email = student.email.strip()
            if student_email.casefold() == admin_email_key:
                continue
            invitation_rows.append(SheetInvitations(
                sheet_id=new_sheet.sheet_id,
                student_id=student.student_id,
                recipient_email=student_email,
                status="pending"
            ))
        db.session.add_all(invitation_rows)
        generation_request.google_sheet_record_id = new_sheet.sheet_id
        generation_request.status = "created"
        generation_request.error_message = None
        db.session.flush()
        database_commit_attempted = True
        timed_call(
            "commit_sheet_and_invitation_outbox",
            db.session.commit,
            student_count=len(students)
        )
        sheet_record_committed = True

        try:
            queued = enqueue_sheet_invitations(
                current_app._get_current_object(),
                [invitation.invitation_id for invitation in invitation_rows]
            )
            if not queued:
                current_app.logger.warning(
                    "Sheet invitations remain pending because the background worker is unavailable sheet_id=%s",
                    new_sheet.sheet_id
                )
        except Exception:
            current_app.logger.exception(
                "Could not queue sheet invitations sheet_id=%s",
                new_sheet.sheet_id
            )

        total_duration_ms = (perf_counter() - request_started) * 1000
        total_log = current_app.logger.warning if total_duration_ms >= 1000 else current_app.logger.info
        total_log(
            "generate_sheet timing operation=total status=ok duration_ms=%.1f student_count=%s",
            total_duration_ms,
            len(students)
        )
        return jsonify({
            "success": True,
            "sheet_created": True,
            "url": spreadsheet_url,
            "sheet_id": spreadsheet_id,
            "columns": custom_cols,
            "request_key": request_key,
            "invitations": _sheet_invitation_summary(new_sheet.sheet_id)
        })

    except Exception as e:
        db.session.rollback()
        preserve_google_sheet = False
        if database_commit_attempted and not sheet_record_committed and generation_request:
            try:
                db.session.expire_all()
                persisted_generation = db.session.get(
                    SheetGenerationRequests, generation_request.request_id
                )
                sheet_record_committed = bool(
                    persisted_generation
                    and persisted_generation.status == "created"
                    and new_sheet
                    and persisted_generation.google_sheet_record_id == new_sheet.sheet_id
                )
            except Exception:
                # A failed DB connection cannot tell us whether COMMIT reached the
                # server. Keep the Google file to avoid deleting a committed record.
                preserve_google_sheet = True
                db.session.rollback()
                current_app.logger.exception(
                    "Could not verify sheet commit after database error; preserving Google Sheet id=%s",
                    spreadsheet_id
                )
        cleanup_confirmed = spreadsheet_id is None
        if (
            spreadsheet_id
            and client
            and shared_permission_attempts
            and not sheet_record_committed
            and not preserve_google_sheet
        ):
            attempted_emails = {email.casefold() for email in shared_permission_attempts}
            try:
                permissions = timed_call(
                    "google_cleanup_list_permissions",
                    lambda: client.list_permissions(spreadsheet_id),
                    sheet_id=spreadsheet_id
                )
            except Exception as permission_list_error:
                current_app.logger.error(
                    "Could not list student permissions for partial sheet id=%s error_type=%s",
                    spreadsheet_id,
                    permission_list_error.__class__.__name__
                )
            else:
                if not isinstance(permissions, (list, tuple)):
                    current_app.logger.error(
                        "Google returned an invalid permission list for partial sheet id=%s",
                        spreadsheet_id
                    )
                    permissions = []
                for permission in permissions:
                    if not isinstance(permission, dict):
                        continue
                    permission_email = str(permission.get("emailAddress") or "").casefold()
                    permission_id = permission.get("id")
                    if (
                        permission.get("type") != "user"
                        or permission.get("role") == "owner"
                        or permission_email not in attempted_emails
                        or not permission_id
                    ):
                        continue
                    try:
                        timed_call(
                            "google_cleanup_revoke_student_permission",
                            lambda permission_id=permission_id: client.remove_permission(
                                spreadsheet_id, permission_id
                            ),
                            sheet_id=spreadsheet_id
                        )
                    except Exception as permission_remove_error:
                        current_app.logger.error(
                            "Could not revoke student permission for partial sheet id=%s error_type=%s",
                            spreadsheet_id,
                            permission_remove_error.__class__.__name__
                        )
        if spreadsheet_id and client and not sheet_record_committed and not preserve_google_sheet:
            try:
                timed_call(
                    "google_cleanup_delete_spreadsheet",
                    lambda: client.del_spreadsheet(spreadsheet_id),
                    sheet_id=spreadsheet_id
                )
                cleanup_confirmed = True
            except Exception as cleanup_error:
                cleanup_confirmed = False
                current_app.logger.error(
                    "Could not remove partial Google Sheet id=%s error_type=%s",
                    spreadsheet_id,
                    cleanup_error.__class__.__name__
                )

        if generation_reserved and not sheet_record_committed and not preserve_google_sheet:
            try:
                current_generation = (
                    db.session.get(SheetGenerationRequests, generation_request.request_id)
                    if generation_request else None
                )
                if current_generation and current_generation.status != "created":
                    uncertain = create_attempt_started and (
                        create_outcome_uncertain or not cleanup_confirmed
                    )
                    current_generation.status = "uncertain" if uncertain else "failed"
                    current_generation.error_message = (
                        f"{e.__class__.__name__}: {e}"
                    )[:1000]
                    current_generation.updated_at = datetime.utcnow()
                    db.session.commit()
            except Exception:
                db.session.rollback()
                current_app.logger.exception("Could not update sheet generation request status")
        current_app.logger.warning(
            "generate_sheet timing operation=total status=error duration_ms=%.1f error_type=%s",
            (perf_counter() - request_started) * 1000,
            e.__class__.__name__
        )
        if isinstance(e, GoogleSheetsAuthorizationError):
            return jsonify({"success": False, "error": str(e)}), 503
        import traceback
        current_app.logger.error(
            "generate_sheet() failed after %.1f ms:\n%s",
            (perf_counter() - request_started) * 1000,
            traceback.format_exc()
        )
        return jsonify({
            "success": False,
            "error": "Failed to generate sheet. Please try again."
        }), 500


@admin_bp.route("/get_all_sheets", methods=["GET"])
def get_all_sheets():
    if 'user_id' not in session or session.get('role') != 'admin':
        return abort(401)

    sheets = GoogleSheets.query.filter_by(
        college_id=session['user_id'],
        is_active=True
    ).order_by(GoogleSheets.created_at.desc()).all()

    invitation_counts = {}
    sheet_ids = [sheet.sheet_id for sheet in sheets]
    if sheet_ids:
        rows = db.session.query(
            SheetInvitations.sheet_id,
            SheetInvitations.status,
            db.func.count(SheetInvitations.invitation_id)
        ).filter(
            SheetInvitations.sheet_id.in_(sheet_ids)
        ).group_by(
            SheetInvitations.sheet_id,
            SheetInvitations.status
        ).all()
        for sheet_id, status, count in rows:
            invitation_counts.setdefault(
                sheet_id, {"pending": 0, "sending": 0, "sent": 0, "failed": 0}
            )[status] = count

    sheet_list = []
    for s in sheets:
        cols = _json.loads(s.columns_json) if s.columns_json else []
        name = s.custom_name or (", ".join(cols)[:50] if cols else f"Sheet #{s.sheet_id}")
        counts = invitation_counts.get(s.sheet_id, {})
        sent = counts.get("sent", 0)
        pending = counts.get("pending", 0) + counts.get("sending", 0)
        failed = counts.get("failed", 0)
        sheet_list.append({
            "sheet_id": s.sheet_id,
            "google_sheet_id": s.google_sheet_id,
            "url": s.google_sheet_url,
            "name": name,
            "columns": cols,
            "created_at": s.created_at.strftime("%Y-%m-%d %H:%M") if s.created_at else None,
            "last_synced": s.last_synced.strftime("%Y-%m-%d %H:%M") if s.last_synced else None,
            "invitations": {
                "total": sent + pending + failed,
                "sent": sent,
                "succeeded": sent,
                "pending": pending,
                "failed": failed
            }
        })

    return jsonify({
        "success": True,
        "count": len(sheet_list),
        "sheets": sheet_list
    })


@admin_bp.route("/retry_sheet_invitations", methods=["POST"])
def retry_sheet_invitations():
    if 'user_id' not in session or session.get('role') != 'admin':
        return abort(401)

    data = request.get_json() or {}
    try:
        sheet_id = int(data.get("sheet_id"))
    except (TypeError, ValueError):
        return jsonify({"success": False, "message": "Sheet ID is required."}), 400

    sheet = GoogleSheets.query.filter_by(
        sheet_id=sheet_id,
        college_id=session["user_id"],
        is_active=True
    ).first()
    if not sheet:
        return jsonify({"success": False, "message": "Sheet not found."}), 404

    now = datetime.utcnow()
    stale_seconds = int(current_app.config.get("SHEET_INVITATION_STALE_SECONDS", 120))
    stale_before = now - timedelta(seconds=max(30, stale_seconds))
    eligible = SheetInvitations.query.filter_by(sheet_id=sheet.sheet_id).filter(
        or_(
            SheetInvitations.status.in_(("pending", "failed")),
            (SheetInvitations.status == "sending") &
            (SheetInvitations.updated_at <= stale_before)
        )
    )
    requeued = eligible.update({
        "status": "pending",
        "updated_at": now,
        "last_error": None
    }, synchronize_session=False)
    db.session.commit()

    pending_ids = [invitation_id for (invitation_id,) in db.session.query(
        SheetInvitations.invitation_id
    ).filter_by(sheet_id=sheet.sheet_id, status="pending").all()]
    queued = enqueue_sheet_invitations(
        current_app._get_current_object(), pending_ids
    )
    if not queued:
        current_app.logger.warning(
            "Sheet invitation retry remains pending sheet_id=%s",
            sheet.sheet_id
        )

    return jsonify({
        "success": True,
        "requeued": requeued,
        "queued": queued,
        "invitations": _sheet_invitation_summary(sheet.sheet_id)
    })


@admin_bp.route("/rename_sheet", methods=["POST"])
def rename_sheet():
    if 'user_id' not in session or session.get('role') != 'admin':
        return abort(401)

    data = request.get_json() or {}
    sheet_id = data.get('sheet_id')
    new_name = (data.get('name') or '').strip()

    if not sheet_id:
        return jsonify({"success": False, "message": "Sheet ID missing"}), 400

    if not new_name:
        return jsonify({"success": False, "message": "Name cannot be empty"}), 400

    if len(new_name) > 50:
        return jsonify({"success": False, "message": "Name too long (max 50 chars)"}), 400

    sheet = GoogleSheets.query.filter_by(
        sheet_id=sheet_id,
        college_id=session['user_id'],
        is_active=True
    ).first()

    if not sheet:
        return jsonify({"success": False, "message": "Sheet not found"}), 404

    try:
        sheet.custom_name = new_name
        db.session.commit()
        return jsonify({"success": True, "name": new_name})
    except Exception as e:
        db.session.rollback()
        return jsonify({"success": False, "message": "Database error"}), 500


@admin_bp.route("/delete_sheet", methods=["POST"])
def delete_sheet():
    if 'user_id' not in session or session.get('role') != 'admin':
        return abort(401)

    data = request.get_json() or {}
    sheet_id = data.get('sheet_id')

    if not sheet_id:
        return jsonify({"success": False, "message": "Sheet ID missing"}), 400

    sheet = GoogleSheets.query.filter_by(
        sheet_id=sheet_id,
        college_id=session['user_id'],
        is_active=True
    ).first()

    if not sheet:
        return jsonify({"success": False, "message": "Sheet not found"}), 404

    # Try deleting from Google Drive first
    drive_error = None
    try:
        client = get_gspread_client()
        client.del_spreadsheet(sheet.google_sheet_id)
    except Exception as e:
        drive_error = str(e)

    # Mark as inactive in DB (soft delete)
    try:
        sheet.is_active = False
        db.session.commit()
    except Exception as e:
        db.session.rollback()
        return jsonify({"success": False, "message": "Database error"}), 500

    return jsonify({
        "success": True,
        "drive_deleted": drive_error is None,
        "drive_warning": drive_error
    })


@admin_bp.route("/sync_sheet", methods=["POST"])
def sync_sheet():
    if 'user_id' not in session or session.get('role') != 'admin':
        return abort(401)

    data = request.get_json() or {}
    mode = data.get('mode', 'preview')  # 'preview' or 'confirm'
    sheet_id = data.get('sheet_id')

    if sheet_id:
        active_sheet = GoogleSheets.query.filter_by(
            sheet_id=sheet_id,
            college_id=session['user_id'],
            is_active=True
        ).first()
    else:
        # Fallback: use most recent active sheet
        active_sheet = GoogleSheets.query.filter_by(
            college_id=session['user_id'],
            is_active=True
        ).order_by(GoogleSheets.created_at.desc()).first()

    if not active_sheet:
        return jsonify({"success": False, "message": "No active sheet found. Create one first."}), 400

    if mode not in {'preview', 'confirm'}:
        return jsonify({"success": False, "message": "Invalid mode"}), 400

    try:
        client = get_gspread_client()
        spreadsheet = client.open_by_key(active_sheet.google_sheet_id)
        all_values = spreadsheet.sheet1.get_all_values()
    except GoogleSheetsAuthorizationError as exc:
        return jsonify({"success": False, "message": str(exc)}), 503
    except Exception:
        current_app.logger.exception("Could not read Google Sheet for sync")
        return jsonify({"success": False, "message": "Could not read the Google Sheet. Check its access and try again."}), 500

    if not all_values or len(all_values) < 2:
        return jsonify({"success": False, "message": "Sheet is empty"}), 400

    headers = [str(header or '').strip() for header in all_values[0]]
    header_indexes = {}
    for index, header in enumerate(headers):
        if not header:
            continue
        key = header.casefold()
        if key in header_indexes:
            return jsonify({"success": False, "message": "Sheet contains duplicate column headers."}), 400
        header_indexes[key] = index

    if 'prn' not in header_indexes:
        return jsonify({"success": False, "message": "Sheet missing required PRN column"}), 400
    if 'full name' not in header_indexes:
        return jsonify({"success": False, "message": "Sheet missing required Full Name column"}), 400

    try:
        custom_cols = _json.loads(active_sheet.columns_json or '[]')
    except (TypeError, ValueError):
        return jsonify({"success": False, "message": "Saved custom column settings are invalid."}), 400
    if not isinstance(custom_cols, list) or any(not isinstance(col, str) or not col.strip() for col in custom_cols):
        return jsonify({"success": False, "message": "Saved custom column settings are invalid."}), 400
    custom_cols = [col.strip() for col in custom_cols]
    normalized_custom_cols = [col.casefold() for col in custom_cols]
    if len(set(normalized_custom_cols)) != len(normalized_custom_cols):
        return jsonify({"success": False, "message": "Saved custom column settings contain duplicates."}), 400
    if any(col not in header_indexes for col in normalized_custom_cols):
        return jsonify({"success": False, "message": "A saved custom column is missing from the Google Sheet."}), 400

    custom_col_indexes = [(header_indexes[col.casefold()], col) for col in custom_cols]
    unmatched = []
    skipped = []
    successful_rows = []
    preview_rows = []

    for values in all_values[1:]:
        row = list(values)
        if len(row) < len(headers):
            row.extend([''] * (len(headers) - len(row)))

        prn = str(row[header_indexes['prn']] or '').strip()
        if not prn:
            continue

        row_data = {headers[index]: str(row[index] or '').strip() for index in range(len(headers)) if headers[index]}
        student = Students.query.filter_by(prn=prn, college_id=session['user_id']).first()
        if not student:
            unmatched.append(prn)
            row_data['_status'] = 'unmatched'
        else:
            extra = {
                col_name: str(row[index] or '').strip()
                for index, col_name in custom_col_indexes
                if str(row[index] or '').strip()
            }
            if not extra:
                skipped.append(prn)
                row_data['_status'] = 'skipped'
            else:
                row_data['_status'] = 'success'
                successful_rows.append((student, extra))
        preview_rows.append(row_data)

    if mode == 'preview':
        return jsonify({
            "success": True,
            "headers": [header for header in headers if header],
            "report": {
                "success_count": len(successful_rows),
                "total_rows": len(successful_rows) + len(unmatched) + len(skipped),
                "unmatched": unmatched,
                "skipped": skipped,
                "rows": preview_rows
            }
        })

    # Confirmation deliberately uses only the freshly fetched Google Sheet data;
    # no row values from the browser are accepted here.
    saved_count = 0
    for student, extra in successful_rows:
        existing = StudentScholarshipData.query.filter_by(
            student_id=student.student_id,
            college_id=session['user_id']
        ).first()

        if existing:
            old_extra = _json.loads(existing.extra_data) if existing.extra_data else {}
            old_extra.update(extra)
            existing.extra_data = _json.dumps(old_extra)
            existing.added_via = "google_sheet"
        else:
            db.session.add(StudentScholarshipData(
                student_id=student.student_id,
                college_id=session['user_id'],
                application_id="",
                category="",
                scheme_name="",
                status="Pending",
                added_via="google_sheet",
                extra_data=_json.dumps(extra)
            ))
        saved_count += 1

    try:
        active_sheet.last_synced = datetime.utcnow()
        db.session.commit()
    except Exception:
        db.session.rollback()
        current_app.logger.exception("Database commit failed while syncing a Google Sheet")
        return jsonify({"success": False, "message": "Database error"}), 500

    return jsonify({
        "success": True,
        "saved": saved_count,
        "unmatched": len(unmatched),
        "skipped": len(skipped)
    })



@admin_bp.route("/export_data", methods=["GET"])
def export_data():
    if 'user_id' not in session or session.get('role') != 'admin':
        return abort(401)

    dept_filter = request.args.get('department')
    year_filter = request.args.get('year')

    query = Students.query.filter_by(college_id=session['user_id'])
    if dept_filter:
        query = query.filter_by(department=dept_filter)
    if year_filter:
        query = query.filter_by(year=year_filter)

    students = query.order_by(Students.student_id.asc()).all()

    from openpyxl.styles import Font, PatternFill
    from openpyxl.utils import get_column_letter

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Student Data"

    # Collect all unique extra_data keys across all students
    extra_keys = []
    for student in students:
        scholarship = StudentScholarshipData.query.filter_by(
            student_id=student.student_id,
            college_id=session['user_id']
        ).first()
        if scholarship and scholarship.extra_data:
            try:
                extra = _json.loads(scholarship.extra_data)
                for k in extra.keys():
                    if k not in extra_keys:
                        extra_keys.append(k)
            except Exception:
                pass

    # Build fixed headers + dynamic extra headers
    fixed_headers = [
        "PRN", "FULL NAME", "EMAIL", "CONTACT",
        "DEPARTMENT", "YEAR", "VERIFIED", "JOINED AT"
    ]
    all_headers = fixed_headers + extra_keys

    # Style header row — saffron background
    header_fill = PatternFill(
        start_color="F97316", end_color="F97316", fill_type="solid"
    )
    header_font = Font(bold=True, color="FFFFFF")

    for col_idx, header in enumerate(all_headers, start=1):
        cell = ws.cell(row=1, column=col_idx, value=header)
        cell.fill = header_fill
        cell.font = header_font

    # Write student rows — all cells editable (no protection)
    for row_idx, student in enumerate(students, start=2):
        scholarship = StudentScholarshipData.query.filter_by(
            student_id=student.student_id,
            college_id=session['user_id']
        ).first()

        extra = {}
        if scholarship and scholarship.extra_data:
            try:
                extra = _json.loads(scholarship.extra_data)
            except Exception:
                extra = {}

        ws.cell(row=row_idx, column=1, value=student.prn)
        ws.cell(row=row_idx, column=2, value=student.full_name)
        ws.cell(row=row_idx, column=3, value=student.email)
        ws.cell(row=row_idx, column=4, value=student.contact_number)
        ws.cell(row=row_idx, column=5, value=student.department)
        ws.cell(row=row_idx, column=6, value=student.year)
        ws.cell(row=row_idx, column=7, value="Yes" if student.is_verified else "No")
        ws.cell(row=row_idx, column=8, value=student.joined_at.strftime("%Y-%m-%d") if student.joined_at else "")

        for extra_idx, key in enumerate(extra_keys, start=len(fixed_headers) + 1):
            ws.cell(row=row_idx, column=extra_idx, value=extra.get(key, ""))

    # Set column widths
    col_widths = [20, 28, 32, 16, 22, 12, 10, 14]
    for i, width in enumerate(col_widths, start=1):
        ws.column_dimensions[get_column_letter(i)].width = width
    for i in range(len(fixed_headers) + 1, len(all_headers) + 1):
        ws.column_dimensions[get_column_letter(i)].width = 22

    buffer = BytesIO()
    wb.save(buffer)
    buffer.seek(0)

    if dept_filter:
        label = f"Dept_{dept_filter}"
    elif year_filter:
        label = f"Year_{year_filter}"
    else:
        label = "Full_Report"

    college = College.query.filter_by(college_id=session['user_id']).first()
    college_name = college.college_name.replace(' ', '_') if college else str(session['user_id'])
    filename = f"{college_name}_{label}.xlsx"

    return send_file(
        buffer,
        as_attachment=True,
        download_name=filename,
        mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    )

@admin_bp.route("/delete_student", methods=["POST"])
def delete_student():
    if 'user_id' not in session or session.get('role') != 'admin':
        return abort(401)
    data = request.get_json()
    student_id = data.get('student_id')
    student = Students.query.filter_by(student_id=student_id, college_id=session['user_id']).first()
    if not student:
        return jsonify({"success": False})
    try:
        StudentScholarshipData.query.filter_by(student_id=student_id).delete()
        db.session.delete(student)
        db.session.commit()
        return jsonify({"success": True})
    except:
        db.session.rollback()
        return jsonify({"success": False})

@admin_bp.route("/delete_column", methods=["POST"])
def delete_column():
    if 'user_id' not in session or session.get('role') != 'admin':
        return abort(401)
    data = request.get_json()
    col_name = data.get('column', '').strip()
    if not col_name:
        return jsonify({"success": False})
    records = StudentScholarshipData.query.filter_by(college_id=session['user_id']).all()
    try:
        for record in records:
            if record.extra_data:
                extra = _json.loads(record.extra_data)
                if col_name in extra:
                    del extra[col_name]
                    record.extra_data = _json.dumps(extra)
        db.session.commit()
        return jsonify({"success": True})
    except:
        db.session.rollback()
        return jsonify({"success": False})

@admin_bp.route("/update_profile", methods=["POST"])
def update_profile():
    if 'user_id' not in session or session.get('role') != 'admin':
        return jsonify({"success": False, "message": "Unauthorized"}), 401

    data = request.get_json()
    college = College.query.filter_by(college_id=session['user_id']).first()

    if not college:
        return jsonify({"success": False, "message": "College not found"}), 404

    admin_name = (data.get("admin_name") or "").strip()
    admin_phone = (data.get("admin_phone") or "").strip()
    current_password = (data.get("current_password") or "").strip()
    new_password = (data.get("new_password") or "").strip()
    confirm_password = (data.get("confirm_password") or "").strip()

    import re
    from werkzeug.security import check_password_hash, generate_password_hash

    # --- Validate Name ---
    if not admin_name or len(admin_name) < 2:
        return jsonify({"success": False, "field": "admin_name", "message": "Name must be at least 2 characters"}), 400
    if len(admin_name) > 100:
        return jsonify({"success": False, "field": "admin_name", "message": "Name too long (max 100 chars)"}), 400

    # --- Validate Phone ---
    phone_digits = ''.join(filter(str.isdigit, admin_phone))
    if len(phone_digits) != 10:
        return jsonify({"success": False, "field": "admin_phone", "message": "Phone must be exactly 10 digits"}), 400
    if not re.match(r'^[6-9]\d{9}$', phone_digits):
        return jsonify({"success": False, "field": "admin_phone", "message": "Phone must start with 6, 7, 8, or 9"}), 400

    # --- Apply Name + Phone ---
    college.admin_name = admin_name
    college.admin_phone = phone_digits

    # --- Password Change (optional) ---
    if current_password or new_password or confirm_password:
        if not current_password:
            return jsonify({"success": False, "field": "current_password", "message": "Current password is required"}), 400
        if not check_password_hash(college.password, current_password):
            return jsonify({"success": False, "field": "current_password", "message": "Current password is incorrect"}), 400
        if len(new_password) < 8:
            return jsonify({"success": False, "field": "new_password", "message": "New password must be at least 8 characters"}), 400
        if not re.search(r'[A-Z]', new_password):
            return jsonify({"success": False, "field": "new_password", "message": "Password must contain at least one uppercase letter"}), 400
        if not re.search(r'[0-9]', new_password):
            return jsonify({"success": False, "field": "new_password", "message": "Password must contain at least one number"}), 400
        if not re.search(r'[^A-Za-z0-9]', new_password):
            return jsonify({"success": False, "field": "new_password", "message": "Password must contain at least one special character"}), 400
        if new_password != confirm_password:
            return jsonify({"success": False, "field": "confirm_password", "message": "Passwords do not match"}), 400
        if new_password == current_password:
            return jsonify({"success": False, "field": "new_password", "message": "New password must differ from current"}), 400
        college.password = generate_password_hash(new_password)

    try:
        db.session.commit()
        return jsonify({"success": True, "message": "Profile updated successfully"})
    except Exception:
        db.session.rollback()
        return jsonify({"success": False, "message": "Database error"}), 500
