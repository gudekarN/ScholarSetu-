from app.utils import get_academic_year
from flask_mail import Message
from app.models import Students
from datetime import datetime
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
import openpyxl
import json as _json
from io import BytesIO
from flask import send_file
from flask import current_app
from app.models import GoogleSheets
from app.services.google_sheets import get_gspread_client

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

    response = make_response(render_template("admin_dashboard.html", college=college, initials=initials, admin_name=admin_display_name, admin_email=admin_display_email, admin_role=admin_role_label))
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

@admin_bp.route("/generate_sheet", methods=["POST"])
def generate_sheet():
    if 'user_id' not in session or session.get('role') != 'admin':
        return abort(401)

    try:
        data = request.get_json() or {}
        custom_cols = data.get('cols', [])

        if not custom_cols:
            custom_cols = ["Application ID", "Scheme Name", "Category", "Status"]

                # (Multi-sheet support — old sheets remain active until admin deletes them)

        # Get college students
        students = Students.query.filter_by(
            college_id=session['user_id']
        ).order_by(Students.student_id.asc()).all()

        if not students:
            return jsonify({"success": False, "error": "No students found in this college. Cannot create an empty sheet."}), 400

        college = College.query.filter_by(college_id=session['user_id']).first()
        college_name = college.college_name if college else "College"

        # Create Google Sheet
        client = get_gspread_client()
        sheet_title = f"{college_name} - Student Data - {datetime.utcnow().strftime('%Y-%m-%d %H:%M')}"
        spreadsheet = client.create(sheet_title)

        # Share as anyone with link can edit
        spreadsheet.share(None, perm_type='anyone', role='writer')

        worksheet = spreadsheet.sheet1
        worksheet.update_title("Students")

        # Build headers
        fixed_headers = ["PRN", "FULL NAME"]
        all_headers = fixed_headers + custom_cols

        # Build all rows in one batch
        rows_to_write = [all_headers]
        for student in students:
            row = [student.prn, student.full_name] + [""] * len(custom_cols)
            rows_to_write.append(row)

        worksheet.update(values=rows_to_write, range_name='A1')

                # Format header row (bold + saffron background)
        worksheet.format('1:1', {
            "backgroundColor": {"red": 0.976, "green": 0.451, "blue": 0.086},
            "textFormat": {"bold": True, "foregroundColor": {"red": 1, "green": 1, "blue": 1}}
        })

        # Protect columns A (PRN) and B (FULL NAME) — only owner can edit
        try:
            spreadsheet.batch_update({
                "requests": [{
                    "addProtectedRange": {
                        "protectedRange": {
                            "range": {
                                "sheetId": worksheet.id,
                                "startColumnIndex": 0,
                                "endColumnIndex": 2
                            },
                            "description": "PRN and Full Name are locked",
                            "warningOnly": False,
                            "editors": {
                                "users": [],
                                "groups": [],
                                "domainUsersCanEdit": False
                            }
                        }
                    }
                }, {
                    "addProtectedRange": {
                        "protectedRange": {
                            "range": {
                                "sheetId": worksheet.id,
                                "startRowIndex": 0,
                                "endRowIndex": 1
                            },
                            "description": "Header row locked",
                            "warningOnly": False,
                            "editors": {
                                "users": [],
                                "groups": [],
                                "domainUsersCanEdit": False
                            }
                        }
                    }
                }]
            })
        except Exception as protect_err:
            print(f"Warning: Could not add protected ranges: {protect_err}")

                # Default name = comma-joined column names, capped at 50 chars
        default_name = ", ".join(custom_cols)[:50]

        # Save to DB
        new_sheet = GoogleSheets(
            college_id=session['user_id'],
            google_sheet_url=spreadsheet.url,
            google_sheet_id=spreadsheet.id,
            custom_name=default_name,
            columns_json=_json.dumps(custom_cols),
            is_active=True
        )
        db.session.add(new_sheet)
        db.session.commit()

        return jsonify({
            "success": True,
            "url": spreadsheet.url,
            "sheet_id": spreadsheet.id,
            "columns": custom_cols
        })

    except Exception as e:
        db.session.rollback()
        if 'spreadsheet' in locals() and spreadsheet:
            try:
                client.del_spreadsheet(spreadsheet.id)
            except Exception:
                pass
        import traceback
        current_app.logger.error("generate_sheet() failed:\n%s", traceback.format_exc())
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

    sheet_list = []
    for s in sheets:
        cols = _json.loads(s.columns_json) if s.columns_json else []
        name = s.custom_name or (", ".join(cols)[:50] if cols else f"Sheet #{s.sheet_id}")
        sheet_list.append({
            "sheet_id": s.sheet_id,
            "google_sheet_id": s.google_sheet_id,
            "url": s.google_sheet_url,
            "name": name,
            "columns": cols,
            "created_at": s.created_at.strftime("%Y-%m-%d %H:%M") if s.created_at else None,
            "last_synced": s.last_synced.strftime("%Y-%m-%d %H:%M") if s.last_synced else None
        })

    return jsonify({
        "success": True,
        "count": len(sheet_list),
        "sheets": sheet_list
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
    confirm_rows = data.get('rows', [])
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

    # PREVIEW MODE — fetch from Google Sheet
    if mode == 'preview':
        try:
            client = get_gspread_client()
            spreadsheet = client.open_by_key(active_sheet.google_sheet_id)
            worksheet = spreadsheet.sheet1
            all_values = worksheet.get_all_values()
        except Exception as e:
            return jsonify({"success": False, "message": f"Could not read sheet: {str(e)}"}), 500

        if not all_values or len(all_values) < 2:
            return jsonify({"success": False, "message": "Sheet is empty"}), 400

        headers = [h.strip() for h in all_values[0]]

        if 'PRN' not in headers:
            return jsonify({"success": False, "message": "Sheet missing required PRN column"}), 400

        prn_col = headers.index('PRN')

        skip_cols = {
            'prn', 'full name', 'email', 'contact number', 'contact',
            'department', 'year', 'verified', 'joined at'
        }
        custom_col_indices = [
            (i, headers[i]) for i in range(len(headers))
            if headers[i].strip().lower() not in skip_cols and headers[i].strip() != ''
        ]

        success_count = 0
        unmatched = []
        skipped = []
        rows = []

        for row in all_values[1:]:
            # Pad row if shorter than headers
            while len(row) < len(headers):
                row.append('')

            prn = str(row[prn_col]).strip() if row[prn_col] else None
            if not prn:
                continue

            row_data = {headers[i]: str(row[i]).strip() for i in range(len(headers))}

            student = Students.query.filter_by(
                prn=prn,
                college_id=session['user_id']
            ).first()

            if not student:
                unmatched.append(prn)
                row_data['_status'] = 'unmatched'
                rows.append(row_data)
                continue

            # Check if AT LEAST ONE custom column is filled
            any_filled = any(
                row[i] is not None and str(row[i]).strip() != ''
                for i, _ in custom_col_indices
            )
            if not any_filled:
                skipped.append(prn)
                row_data['_status'] = 'skipped'
                rows.append(row_data)
                continue

            success_count += 1
            row_data['_status'] = 'success'
            rows.append(row_data)

        return jsonify({
            "success": True,
            "headers": [h for h in headers if h],
            "report": {
                "success_count": success_count,
                "total_rows": success_count + len(unmatched) + len(skipped),
                "unmatched": unmatched,
                "skipped": skipped,
                "rows": rows
            }
        })

    # CONFIRM MODE — save to DB
    elif mode == 'confirm':
        if not confirm_rows:
            return jsonify({"success": False, "message": "No rows to save"}), 400

        skip_cols = {
            'prn', 'full name', 'email', 'contact number', 'contact',
            'department', 'year', 'verified', 'joined at', '_status'
        }
        saved_count = 0

        for row_data in confirm_rows:
            prn = str(row_data.get('PRN', '')).strip()
            if not prn:
                continue

            student = Students.query.filter_by(
                prn=prn,
                college_id=session['user_id']
            ).first()

            if not student:
                continue

            extra = {}
            for col_name, val in row_data.items():
                if col_name.lower() not in skip_cols:
                    if val is not None and str(val).strip() != '':
                        extra[col_name] = str(val).strip()

            # Save if at least one column has data
            if not extra:
                continue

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
                record = StudentScholarshipData(
                    student_id=student.student_id,
                    college_id=session['user_id'],
                    application_id="",
                    category="",
                    scheme_name="",
                    status="Pending",
                    added_via="google_sheet",
                    extra_data=_json.dumps(extra)
                )
                db.session.add(record)

            saved_count += 1

        try:
            active_sheet.last_synced = datetime.utcnow()
            db.session.commit()
        except Exception as e:
            db.session.rollback()
            return jsonify({"success": False, "message": "Database error"}), 500

        return jsonify({"success": True, "saved": saved_count})

    return jsonify({"success": False, "message": "Invalid mode"}), 400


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