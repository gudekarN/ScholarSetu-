import json
import os
from flask import jsonify
from datetime import datetime
from app.models import Students, Notices, College, Queries, QueryReplies, StoryImages, StepReports, NoticeReads
from app.extensions import db
from flask import abort
from flask import make_response
from flask import render_template
from flask import request
from flask import Blueprint
from flask import session
from flask import redirect
from flask import url_for
from app.utils import (
    MATCH_STATUS_LABELS,
    MAX_ANNUAL_INCOME,
    evaluate_eligibility_statuses,
)
import math
import re


student_bp=Blueprint('student', __name__, url_prefix="/student")

@student_bp.route("/dashboard")
def dashboard():
    if 'user_id' not in session or session.get('role') != 'student':
        session.clear()  # wipe any partial/wrong session
        return redirect(url_for('auth.login'))

    db_student = Students.query.filter_by(student_id=session["user_id"]).first()
    if not db_student:
        session.clear()
        return redirect(url_for('auth.login'))

    name = db_student.full_name.strip().split()

    if len(name) == 1:
        initials = name[0][0].upper()
    else:
        initials = (name[0][0] + name[-1][0]).upper()

    full_name=db_student.full_name
    prn=db_student.prn
    db_college=College.query.filter_by(college_id=db_student.college_id).first()
    if not db_college:
        session.clear()
        return redirect(url_for('auth.login'))
    if not db_college.status:
        session.clear()
        return redirect(url_for('auth.login') + '?error=college_inactive')
    college_name=db_college.college_name


    response = make_response(render_template("student_dashboard.html", full_name=full_name, initials=initials, prn=prn, college_name=college_name))
    response.headers['Cache-Control'] = 'no-store, no-cache, must-revalidate, max-age=0'
    response.headers['Pragma']        = 'no-cache'
    response.headers['Expires']       = '0'
    return response

@student_bp.route("/get_notices")
def get_notices():
    if 'user_id' not in session or session["role"]!="student":
        return abort(401)

    db_student = Students.query.filter_by(student_id=session["user_id"]).first()

    if db_student:
        college_id = db_student.college_id

        notices=Notices.query.filter_by(college_id=college_id).order_by(Notices.posted_at.desc()).all()

        data=[]

        for notice in notices:
            is_read = NoticeReads.query.filter_by(
                notice_id=notice.notice_id,
                student_id=session["user_id"]
            ).first() is not None

            data.append({
                "notice_id": notice.notice_id,
                "title": notice.title,
                "content": notice.content,
                "type": notice.type,
                "deadline_date": str(notice.deadline_date) if notice.deadline_date else None,
                "posted_at": notice.posted_at.strftime("%d %b %Y") if notice.posted_at else None,
                "is_read": is_read
            })

        return jsonify({"success": True, "notices": data})
    
    # for fallback
    return jsonify({"success": False, "notices": []})

@student_bp.route("/get_questions")
def get_questions():
    if 'user_id' not in session or session["role"]!="student":
        return abort(401)

    db_student=Students.query.filter_by(student_id=session["user_id"]).first()

    if db_student:
        db_queries=Queries.query.filter_by(college_id=db_student.college_id).order_by(Queries.posted_at.desc()).all()

        queries=[]

        for query in db_queries:
            db_queryReplies=QueryReplies.query.filter_by(query_id=query.query_id).order_by(QueryReplies.replied_at.asc()).all()

            queryReplies=[]

            for reply in db_queryReplies:
                queryReplies.append({
                    "reply_id": reply.reply_id,  
                    "is_admin": reply.is_admin,
                    "reply_text": reply.reply_text,
                    "replied_at": str(reply.replied_at)
                })

           
            queries.append({
                "query_id": query.query_id,
                "question_text": query.question_text,
                "replies": queryReplies,
                "is_answered": query.is_answered,
                "posted_at": str(query.posted_at)
            })

        return jsonify({"success":True, "questions": queries})
    
    return jsonify({"success": False})

@student_bp.route("/post_question", methods=["POST"])
def post_question():
    if 'user_id' not in session or session["role"]!="student":
        return abort(401)

    data=request.get_json()

    question_text=data.get("question_text")

    if not question_text or len(question_text.strip()) < 20:
        return jsonify({"success": False, "message": "Question must be at least 20 characters"})

    if len(question_text.strip()) > 500:
        return jsonify({"success": False, "message": "Question cannot exceed 500 characters"})

    db_student=Students.query.filter_by(student_id=session["user_id"]).first()

    if db_student:
        query=Queries(
            student_id= session["user_id"],
            college_id= db_student.college_id,
            question_text= question_text,
            is_answered= False
        )

        try:
            db.session.add(query)
            db.session.commit()
            formatted_datetime = query.posted_at.strftime("%d %b %Y")
            return jsonify({"success": True, "query_id": query.query_id, "posted_at": formatted_datetime})

        except Exception as e:
            db.session.rollback()
            return jsonify({"success":False})
    
    return jsonify({"success": False})

@student_bp.route("/post_reply", methods=["POST"])
def post_reply():
    if 'user_id' not in session or session["role"]!="student":
        return abort(401)

    data=request.get_json()

    query_id=data.get("query_id")
    reply_text=data.get("reply_text")

    if not reply_text or len(reply_text.strip()) < 3:
        return jsonify({"success": False, "message": "Reply must be at least 3 characters"})

    if len(reply_text.strip()) > 1000:
        return jsonify({"success": False, "message": "Reply cannot exceed 1000 characters"})

    # Verify query exists and belongs to student's college (cross-college protection)
    db_student = Students.query.filter_by(student_id=session["user_id"]).first()
    if not db_student:
        return jsonify({"success": False, "message": "Student not found"})

    query = Queries.query.filter_by(query_id=query_id, college_id=db_student.college_id).first()
    if not query:
        return jsonify({"success": False, "message": "Query not found or access denied"})

    queryReply=QueryReplies(
        query_id=query_id,
        responder_id=session['user_id'], 
        is_admin=False, 
        reply_text=reply_text.strip()
    )

    try:
        db.session.add(queryReply)
        db.session.commit()
        return jsonify({"success": True})

    except Exception as e:
        db.session.rollback()
        return jsonify({"success": False, "message": "Server error"})


def _parse_exact_income(raw_value):
    """Parse exact annual family income in whole rupees.

    Returns (income_int_or_none, error_message_or_none).
    Missing/blank returns (None, None) so the matcher reports needs_student_information.
    """
    if raw_value is None:
        return None, None
    if isinstance(raw_value, bool):
        return None, "Annual family income must be a valid whole-rupee number."
    if isinstance(raw_value, str):
        stripped = raw_value.strip()
        if not stripped:
            return None, None
        if not re.fullmatch(r'\d+', stripped):
            return None, "Annual family income must be a non-negative whole-rupee amount."
        value = int(stripped)
    elif isinstance(raw_value, int):
        value = raw_value
    elif isinstance(raw_value, float):
        if not math.isfinite(raw_value) or not raw_value.is_integer():
            return None, "Annual family income must be a whole-rupee amount."
        value = int(raw_value)
    else:
        return None, "Annual family income must be a valid whole-rupee number."

    if value < 0 or value > MAX_ANNUAL_INCOME:
        return None, (
            f"Annual family income must be between 0 and {MAX_ANNUAL_INCOME} "
            "(form validation limit, not a scholarship eligibility threshold)."
        )
    return value, None


def _parse_ssc_status(raw_value):
    if raw_value is None:
        return None, None
    if not isinstance(raw_value, str):
        return None, "SSC status must be Pass or Fail."
    cleaned = raw_value.strip().casefold()
    if not cleaned:
        return None, None
    if cleaned == "pass":
        return "Pass", None
    if cleaned == "fail":
        return "Fail", None
    return None, "SSC status must be Pass or Fail."


@student_bp.route('/check_eligibility', methods=['POST'])
def check_eligibility_route():
    if session.get('role') != 'student':
        return jsonify({"success": False, "message": "Unauthorized"}), 403

    data = request.get_json(silent=True) or {}
    income_value, income_error = _parse_exact_income(data.get("income"))
    if income_error:
        return jsonify({"success": False, "message": income_error}), 400

    ssc_status, ssc_error = _parse_ssc_status(data.get("ssc_status"))
    if ssc_error:
        return jsonify({"success": False, "message": ssc_error}), 400

    # Course code → (course_level, course_type) mapping
    COURSE_MAP = {
        # School
        'School-11-12':    ('School', None),
        # UG - Technical
        'UG-BE-BTech':     ('UG', 'Technical'),
        'UG-BArch':        ('UG', 'Technical'),
        'UG-BPharm':       ('UG', 'Technical'),
        'UG-BCA':          ('UG', 'Technical'),
        'UG-BBA':          ('UG', 'Technical'),
        # UG - Professional
        'UG-MBBS':         ('UG', 'Professional'),
        'UG-BDS':          ('UG', 'Professional'),
        'UG-BAMS':         ('UG', 'Professional'),
        'UG-BHMS':         ('UG', 'Professional'),
        'UG-BUMS':         ('UG', 'Professional'),
        'UG-BPT':          ('UG', 'Professional'),
        'UG-BSc-Nursing':  ('UG', 'Professional'),
        'UG-BSc-Agri':     ('UG', 'Professional'),
        'UG-LLB':          ('UG', 'Professional'),
        'UG-BEd':          ('UG', 'Professional'),
        'UG-Other-Prof':   ('UG', 'Professional'),
        # UG - Non-Professional
        'UG-BA':           ('UG', 'Non-Professional'),
        'UG-BCom':         ('UG', 'Non-Professional'),
        'UG-BSc':          ('UG', 'Non-Professional'),
        'UG-BFA':          ('UG', 'Non-Professional'),
        'UG-BJMC':         ('UG', 'Non-Professional'),
        'UG-Other-NonProf':('UG', 'Non-Professional'),
        # PG - Technical
        'PG-ME-MTech':     ('PG', 'Technical'),
        'PG-MPharm':       ('PG', 'Technical'),
        'PG-MCA':          ('PG', 'Technical'),
        'PG-MBA':          ('PG', 'Technical'),
        # PG - Professional
        'PG-MD-MS':        ('PG', 'Professional'),
        'PG-LLM':          ('PG', 'Professional'),
        'PG-Other-Prof':   ('PG', 'Professional'),
        # PG - Non-Professional
        'PG-MA':           ('PG', 'Non-Professional'),
        'PG-MCom':         ('PG', 'Non-Professional'),
        'PG-MSc':          ('PG', 'Non-Professional'),
        'PG-Other-NonProf':('PG', 'Non-Professional'),
        # Diploma
        'Diploma-Engg':    ('Diploma', 'Technical'),
        'Diploma-Pharm':   ('Diploma', 'Technical'),
        'Diploma-Hotel':   ('Diploma', 'Technical'),
        'Diploma-Other':   ('Diploma', 'Technical'),
        # ITI
        'ITI':             ('ITI', 'Vocational'),
        # PhD
        'PhD-Tech':        ('PhD', 'Technical'),
        'PhD-Prof':        ('PhD', 'Professional'),
        'PhD-NonProf':     ('PhD', 'Non-Professional'),
    }

    course_code = data.get("course")
    course_level, course_type = COURSE_MAP.get(course_code, (None, None))

    inputs = {
        "domicile":              data.get("domicile"),
        "caste":                 data.get("caste"),
        "religion":              data.get("religion"),
        "income":                income_value,
        "ssc_status":            ssc_status,
        "course_level":          course_level,
        "course_type":           course_type,
        "admission_type":        data.get("admission_type"),
        "year":                  data.get("year"),
        "percentage":            data.get("percentage"),
        "gap_years":             data.get("gap_years"),
        "applicant_type":        data.get("applicant_type"),
        "disability":            data.get("disability"),
        "disability_percentage": data.get("disability_percentage", 0),
        "gender":                data.get("gender"),
        "employment_status":     data.get("employment_status")
    }

    json_path = os.path.join(
        os.path.dirname(__file__), '..', 'static', 'data', 'scholarships.json'
    )

    try:
        with open(json_path, 'r', encoding='utf-8') as f:
            schemes = json.load(f)
    except (FileNotFoundError, json.JSONDecodeError) as e:
        return jsonify({"success": False, "message": "Could not load scholarship data."}), 500

    match_results = evaluate_eligibility_statuses(inputs, schemes)
    match_status_summary = {status: 0 for status in MATCH_STATUS_LABELS}
    for result in match_results:
        match_status_summary[result["match_status"]] += 1

    eligible_schemes = [
        item for item in match_results
        if not item["failed_verified_rules"] and not item["missing_student_info"]
    ]

    return jsonify({
        "success": True,
        "eligible_schemes": eligible_schemes,
        "match_results": match_results,
        "match_status_summary": match_status_summary,
    })


@student_bp.route("/get_story/<process>/<method>")
def get_story(process, method):
    if 'user_id' not in session or session.get('role') != 'student':
        return jsonify({"success": False, "message": "Unauthorized"}), 401
    images = StoryImages.query.filter_by(process=process, method=method)\
               .order_by(StoryImages.step_number.asc()).all()
    if not images:
        return jsonify({"success": False, "message": "No steps found"})
    data = [
        {
            "step_number": img.step_number,
            "image_path": url_for('static', filename=img.image_path),
            "caption": img.caption,
            "description": img.description
        }
        for img in images
    ]
    return jsonify({"success": True, "steps": data})

@student_bp.route("/report_step", methods=["POST"])
def report_step():
    if 'user_id' not in session or session.get('role') != 'student':
        return jsonify({"success": False, "message": "Unauthorized"}), 401
    try:
        data = request.get_json()
        process = data.get('process')
        step_number = data.get('step_number')
        if not process or step_number is None:
            return jsonify({"success": False, "message": "Missing fields"})
        report = StepReports(
            student_id=session['user_id'],
            process=process,
            step_number=step_number
        )
        db.session.add(report)
        db.session.commit()
        return jsonify({"success": True})
    except Exception:
        db.session.rollback()
        return jsonify({"success": False})

@student_bp.route("/mark_notice_read", methods=["POST"])
def mark_notice_read():
    if 'user_id' not in session or session.get('role') != 'student':
        return jsonify({"success": False, "message": "Unauthorized"}), 401

    data = request.get_json()
    notice_id = data.get('notice_id')

    if not notice_id:
        return jsonify({"success": False, "message": "Missing notice_id"})

    existing = NoticeReads.query.filter_by(
        notice_id=notice_id,
        student_id=session['user_id']
    ).first()

    if existing:
        return jsonify({"success": True, "already_read": True})

    try:
        read_record = NoticeReads(
            notice_id=notice_id,
            student_id=session['user_id']
        )
        db.session.add(read_record)
        db.session.commit()
        return jsonify({"success": True, "already_read": False})
    except Exception:
        db.session.rollback()
        return jsonify({"success": False})