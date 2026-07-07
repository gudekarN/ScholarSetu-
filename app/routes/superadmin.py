from flask import session
from flask import render_template, redirect, url_for, make_response
from app.models import SecretKeys, College, StepReports, Students, Notices, InviteTokens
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
