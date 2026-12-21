from flask import session
from flask import render_template, redirect, url_for, make_response
from app.models import SecretKeys, College, StepReports, Students, Notices, InviteTokens, GoogleSheets, NoticeReads
from flask import jsonify
from flask import request
from flask import Blueprint
from app.extensions import db
import secrets
import os
import re
from datetime import timezone, timedelta

# Secret path read from env — route URL below must match SUPERADMIN_SECRET_PATH in .env
SECRET_ADMIN_PATH = os.getenv("SUPERADMIN_SECRET_PATH", "default-change-me")


superadmin_bp=Blueprint('superadmin', __name__, url_prefix="/superadmin")

@superadmin_bp.route('/dashboard', methods=['GET', 'POST'])
def dashboard():
    if "user_id" not in session or session["role"]!="superadmin":
        return jsonify({"success": False, "message": "Unauthorized"}), 401

    sa_email = os.getenv("SUPERADMIN_EMAIL", "superadmin@scholarsetu.in")
    sa_initials = "SA"
    if "@" in sa_email:
        name_part = sa_email.split("@")[0]
        if "." in name_part:
            parts = name_part.split(".")
            sa_initials = (parts[0][0] + parts[1][0]).upper() if len(parts) >= 2 else parts[0][:2].upper()
        else:
            sa_initials = name_part[:2].upper()

    from app.utils import get_academic_year

    current_year = get_academic_year()
    year_start = int(current_year.split("-")[0])
    next_year = f"{year_start + 1}-{str(year_start + 2)[-2:]}"

    total_colleges = College.query.filter_by(status=True).count()
    total_students = Students.query.count()
    fourth_year_students = Students.query.filter_by(year="4").count()
    active_notices = Notices.query.filter_by(is_active=True).count()
    active_invites = InviteTokens.query.filter_by(is_active=True).count()

    response = make_response(render_template(
        "superadmin.html",
        sa_email=sa_email,
        sa_initials=sa_initials,
        current_year=current_year,
        next_year=next_year,
        total_colleges=total_colleges,
        total_students=total_students,
        fourth_year_students=fourth_year_students,
        active_notices=active_notices,
        active_invites=active_invites
    ))
    response.headers["Cache-Control"] = "no-store, no-cache, must-revalidate, max-age=0"
    response.headers["Pragma"] = "no-cache"
    response.headers["Expires"] = "0"
    return response

# Route URL is built dynamically from SUPERADMIN_SECRET_PATH env var — rotate the secret in .env only
@superadmin_bp.route(f'/logME/{SECRET_ADMIN_PATH}', methods=['GET'])
def logME():
    return render_template("superadmin_login.html")

@superadmin_bp.route("/generate_key", methods=["GET", "POST"])
def generate_key():
    if request.method=="POST":
        if "user_id" not in session or session["role"]!="superadmin":
            return jsonify({"success": False, "message": "Unauthorized"}), 401
            
        data=request.get_json()

        college_name=data.get('college_name')
        aishe_code=data.get('aishe_code')

        if not college_name or not college_name.strip():
            return jsonify({"success": False, "message": "College name is required"})

        if not aishe_code or not aishe_code.strip():
            return jsonify({"success": False, "message": "AISHE code is required"})

        # Check if AISHE code already has an unused key
        existing_unused_key = SecretKeys.query.filter_by(aishe_code=aishe_code, is_used=False).first()
        if existing_unused_key:
            return jsonify({"success": False, "message": "AISHE code already has an active unused key"})

        # Check if a college with this AISHE code already exists
        existing_college = College.query.filter_by(aishe_code=aishe_code).first()
        if existing_college:
            return jsonify({"success": False, "message": "A college with this AISHE code is already registered"})

        generated_key=secrets.token_urlsafe(32)

        secretkeys=SecretKeys(
            college_name = college_name,
            aishe_code  = aishe_code,
            secret_key  = generated_key
        )

        try:
            db.session.add(secretkeys)
            db.session.commit()

            return jsonify({"success":True, "key":generated_key})

        except Exception as e:
            db.session.rollback()

            return jsonify({"success": False, "message": "Server error, please try again"})

@superadmin_bp.route("/get_colleges", methods=["GET"])
def get_colleges():
    if "user_id" not in session or session["role"]!="superadmin":
        return jsonify({"success": False, "message": "Unauthorized"}), 401

    db_college=College.query.order_by(College.created_at.desc()).all()

    colleges_data =[]

    for college in db_college:
        colleges_data .append({
            "college_id":  college.college_id,
            "college_name": college.college_name,
            "aishe_code": college.aishe_code,
            "district": college.district,
            "college_type": college.college_type,
            "admin_email": college.admin_email,
            "admin_phone": college.admin_phone,
            "status": college.status,
            "created_at": str(college.created_at)
        })

    return jsonify({"success":True, "colleges":colleges_data })
    
@superadmin_bp.route("/toggle_status", methods=["POST"])
def toggle_status():

    if "user_id" not in session or session["role"]!="superadmin":
        return jsonify({"success": False, "message": "Unauthorized"}), 401

    data=request.get_json()

    college_id=data.get("college_id")

    db_college=College.query.filter_by(college_id=college_id).first()

    if db_college:
        db_college.status=not db_college.status

        try:
            db.session.commit()
            return jsonify({"success": True, "new_status": db_college.status})
            
        except Exception as e:
            db.session.rollback()
            return jsonify({"success": False, "message": "Server error, please try again"})

    return jsonify({"success": False, "message": "College not found"})

@superadmin_bp.route("/update_admin_email", methods=["POST"])
def update_admin_email():
    if "user_id" not in session or session["role"]!="superadmin":
        return jsonify({"success": False, "message": "Unauthorized"}), 401
            
    data=request.get_json()

    college_id=data.get("college_id")
    new_email=data.get("new_email")

    email_pattern = r'^[^\s@]+@[^\s@]+\.[^\s@]+$'
    if not new_email or not re.match(email_pattern, new_email):
        return jsonify({"success": False, "message": "Invalid email format"})

    # Also check if email exists in Students table (cross-collision)
    student_email_exists = Students.query.filter_by(email=new_email).first()
    if student_email_exists:
        return jsonify({"success": False, "message": "This email is already used by a student account"})

    NewEmail=College.query.filter_by(admin_email=new_email).first()

    if NewEmail:
        return jsonify({"success":False, "message": "Email already in use"})

    db_college=College.query.filter_by(college_id=college_id).first()

    if db_college:
        db_college.admin_email=new_email

        try:
            db.session.commit()
            return jsonify({"success":True})
        except Exception as e:
            db.session.rollback()
            return jsonify({"success": False, "message": "Server error, please try again"})
    
    return jsonify({"success": False, "message": "College not found"})

@superadmin_bp.route("/get_step_reports")
def get_step_reports():
    if 'user_id' not in session or session.get('role') != 'superadmin':
        return jsonify({"success": False, "message": "Unauthorized"}), 401
    from sqlalchemy import func
    rows = db.session.query(
        StepReports.process,
        StepReports.step_number,
        func.count(StepReports.report_id).label('report_count'),
        func.max(StepReports.reported_at).label('last_reported')
    ).group_by(
        StepReports.process,
        StepReports.step_number
    ).order_by(
        func.count(StepReports.report_id).desc()
    ).all()
    IST = timezone(timedelta(hours=5, minutes=30))
    data = [
        {
            "process": r.process,
            "step_number": r.step_number,
            "report_count": r.report_count,
            "last_reported": r.last_reported.replace(tzinfo=timezone.utc).astimezone(IST).strftime('%d %b %Y, %I:%M %p') if r.last_reported else '—'
        }
        for r in rows
    ]
    return jsonify({"success": True, "reports": data})

@superadmin_bp.route("/clear_step_reports", methods=["POST"])
def clear_step_reports():
    if 'user_id' not in session or session.get('role') != 'superadmin':
        return jsonify({"success": False, "message": "Unauthorized"}), 401
    try:
        data = request.get_json()
        process = data.get('process')
        step_number = data.get('step_number')
        StepReports.query.filter_by(process=process, step_number=step_number).delete()
        db.session.commit()
        return jsonify({"success": True})
    except Exception:
        db.session.rollback()
        return jsonify({"success": False, "message": "Server error, please try again"})


@superadmin_bp.route("/preview-reset", methods=["GET"])
def preview_reset():
    if "user_id" not in session or session["role"] != "superadmin":
        return jsonify({"success": False, "message": "Unauthorized"}), 401

    # Students who will be promoted (non-alumni, not already in 4th Year)
    students_to_promote = Students.query.filter(
        Students.is_alumni == False,
        Students.year.in_(["1st Year", "2nd Year", "3rd Year"])
    ).count()

    # 4th year students who will be marked as alumni
    students_to_alumni = Students.query.filter_by(
        year="4th Year", is_alumni=False
    ).count()

    # Active notices that will be archived
    notices_to_archive = Notices.query.filter_by(is_active=True).count()

    # NoticeReads rows tied to currently-active notices (will be deleted)
    active_notice_ids = [
        n.notice_id for n in Notices.query.filter_by(is_active=True)
                                           .with_entities(Notices.notice_id).all()
    ]
    notice_reads_to_delete = NoticeReads.query.filter(
        NoticeReads.notice_id.in_(active_notice_ids)
    ).count() if active_notice_ids else 0

    # Active google sheets that will be deactivated
    sheets_to_deactivate = GoogleSheets.query.filter_by(is_active=True).count()

    # Active invite tokens that will be deactivated
    invite_tokens_to_deactivate = InviteTokens.query.filter_by(is_active=True).count()

    return jsonify({
        "success": True,
        "students_to_promote": students_to_promote,
        "students_to_alumni": students_to_alumni,
        "notices_to_archive": notices_to_archive,
        "notice_reads_to_delete": notice_reads_to_delete,
        "sheets_to_deactivate": sheets_to_deactivate,
        "invite_tokens_to_deactivate": invite_tokens_to_deactivate
    })


@superadmin_bp.route("/execute-reset", methods=["POST"])
def execute_reset():
    if "user_id" not in session or session["role"] != "superadmin":
        return jsonify({"success": False, "message": "Unauthorized"}), 401

    try:
        # ── Step 1: Capture CURRENT 4th year students BEFORE any promotion ───────────────────
        # These are the ones who completed 4th year — they become alumni.
        # We must capture their IDs first, otherwise Step 2 (promotion)
        # would push 3rd year students into "4th Year" and they would
        # incorrectly be marked as alumni too.
        graduating_ids = [
            s.student_id for s in Students.query.filter_by(
                year="4th Year", is_alumni=False
            ).with_entities(Students.student_id).all()
        ]

        # ── Step 2: Promote students by one year ─────────────────────────────────────────────
        # IMPORTANT: iterate in REVERSE so we don't double-promote.
        # (iterating 1st→2nd first would cause those students to then
        #  match the 2nd→3rd step and get promoted twice, and so on.)
        promotion_order = [
            ("3rd Year", "4th Year"),
            ("2nd Year", "3rd Year"),
            ("1st Year", "2nd Year"),
        ]
        for old_year, new_year in promotion_order:
            Students.query.filter_by(year=old_year, is_alumni=False).update(
                {"year": new_year}, synchronize_session="fetch"
            )

        # ── Step 3: Mark ONLY previously-captured 4th year students as alumni ────────────────
        if graduating_ids:
            Students.query.filter(Students.student_id.in_(graduating_ids)).update(
                {"is_alumni": True}, synchronize_session="fetch"
            )

        # ── Step 3: Archive all active notices ────────────────────────────────────────────
        active_notice_ids = [
            n.notice_id for n in Notices.query.filter_by(is_active=True)
                                               .with_entities(Notices.notice_id).all()
        ]
        Notices.query.filter_by(is_active=True).update(
            {"is_active": False}, synchronize_session="fetch"
        )

        # ── Step 4: Delete NoticeReads for now-archived notices ───────────────────────
        if active_notice_ids:
            NoticeReads.query.filter(
                NoticeReads.notice_id.in_(active_notice_ids)
            ).delete(synchronize_session="fetch")

        # ── Step 5: Deactivate all active google sheets ─────────────────────────────────
        GoogleSheets.query.filter_by(is_active=True).update(
            {"is_active": False}, synchronize_session="fetch"
        )

        # ── Step 6: Deactivate all active invite tokens ────────────────────────────────
        InviteTokens.query.filter_by(is_active=True).update(
            {"is_active": False}, synchronize_session="fetch"
        )

        # ── Commit all steps atomically ───────────────────────────────────────────────
        db.session.commit()

        return jsonify({"success": True, "message": "Academic year reset completed"})

    except Exception as e:
        db.session.rollback()
        return jsonify({"success": False, "error": str(e)})
