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


def _parse_optional_percentage(raw_value, field_label):
    """Parse an optional percentage in [0, 100]. Blank/missing returns (None, None)."""
    if raw_value is None:
        return None, None
    if isinstance(raw_value, bool):
        return None, f"{field_label} must be a valid number between 0 and 100."
    if isinstance(raw_value, str):
        stripped = raw_value.strip()
        if not stripped:
            return None, None
        try:
            value = float(stripped)
        except ValueError:
            return None, f"{field_label} must be a valid number between 0 and 100."
    elif isinstance(raw_value, (int, float)):
        value = float(raw_value)
    else:
        return None, f"{field_label} must be a valid number between 0 and 100."

    if not math.isfinite(value) or value < 0 or value > 100:
        return None, f"{field_label} must be between 0 and 100."
    return value, None


def _parse_optional_choice(raw_value, allowed_map, field_label, allowed_display):
    if raw_value is None:
        return None, None
    if not isinstance(raw_value, str):
        return None, f"{field_label} must be one of: {allowed_display}."
    cleaned = raw_value.strip().casefold()
    if not cleaned:
        return None, None
    canonical = allowed_map.get(cleaned)
    if canonical is None:
        return None, f"{field_label} must be one of: {allowed_display}."
    return canonical, None


def _parse_optional_year(raw_value):
    """Parse nullable academic year of study without defaulting missing values to 1."""
    if raw_value is None:
        return None, None
    if isinstance(raw_value, bool):
        return None, "Year of study must be a positive whole number."
    if isinstance(raw_value, str):
        stripped = raw_value.strip()
        if not stripped:
            return None, None
        if not re.fullmatch(r'\d+', stripped):
            return None, "Year of study must be a positive whole number."
        value = int(stripped)
    elif isinstance(raw_value, int):
        value = raw_value
    else:
        return None, "Year of study must be a positive whole number."

    if value < 1 or value > 5:
        return None, "Year of study must be between 1 and 5."
    return value, None


def _parse_optional_bool(raw_value, field_label):
    """Parse an optional yes/no boolean flag. Blank/missing returns (None, None)."""
    if raw_value is None:
        return None, None
    if isinstance(raw_value, bool):
        return raw_value, None
    if isinstance(raw_value, str):
        cleaned = raw_value.strip().casefold()
        if not cleaned:
            return None, None
        if cleaned in {"yes", "true"}:
            return True, None
        if cleaned in {"no", "false"}:
            return False, None
    return None, f"{field_label} must be Yes or No."


def _parse_optional_gap_years(raw_value):
    """Parse optional non-negative whole-number gap years. Blank/missing returns (None, None)."""
    if raw_value is None:
        return None, None
    if isinstance(raw_value, bool):
        return None, "Gap years must be a non-negative whole number."
    if isinstance(raw_value, str):
        stripped = raw_value.strip()
        if not stripped:
            return None, None
        if not re.fullmatch(r'\d+', stripped):
            return None, "Gap years must be a non-negative whole number."
        value = int(stripped)
    elif isinstance(raw_value, int):
        value = raw_value
    elif isinstance(raw_value, float):
        if not math.isfinite(raw_value) or not raw_value.is_integer():
            return None, "Gap years must be a non-negative whole number."
        value = int(raw_value)
    else:
        return None, "Gap years must be a non-negative whole number."

    if value < 0:
        return None, "Gap years must be a non-negative whole number."
    return value, None


_ALLOWED_DOMICILES = {
    "maharashtra": "Maharashtra",
    "outside maharashtra": "Outside Maharashtra",
}

_ALLOWED_CASTES = {
    "sc": "SC",
    "st": "ST",
    "obc": "OBC",
    "vjnt": "VJNT",
    "sbc": "SBC",
    "sebc": "SEBC",
    "ews": "EWS",
    "open": "Open",
}

_ALLOWED_RELIGIONS = {
    "hindu": "Hindu",
    "muslim": "Muslim",
    "christian": "Christian",
    "buddhist": "Buddhist",
    "jain": "Jain",
    "sikh": "Sikh",
    "parsi": "Parsi",
    "jew": "Jew",
    "other": "Other",
}

_ALLOWED_GENDERS = {
    "male": "Male",
    "female": "Female",
    "other": "Other",
}

_ALLOWED_ADMISSION_TYPES = {
    "regular": "Regular",
    "cap": "CAP",
}

_ALLOWED_APPLICANT_TYPES = {
    "day scholar": "Day Scholar",
    "dayscholar": "Day Scholar",
    "hosteller": "Hosteller",
}

_ALLOWED_FREEDOM_FIGHTER_RELATIONS = {
    "son": "Son",
    "daughter": "Daughter",
    "wife": "Wife",
    "widow": "Widow",
    "none": "None",
    "not applicable": "None",
    "none / not applicable": "None",
}

_ALLOWED_EMPLOYMENT_STATUSES = {
    "unemployed": "Unemployed",
    "parttime": "PartTime",
    "fulltime": "FullTime",
}

_ALLOWED_ADMISSION_EXAM_TYPES = {
    "cet": "CET",
    "neet": "NEET",
    "merit": "Merit",
    "other": "Other",
}

_ALLOWED_CLASSES = {
    "11th": "11th",
    "11": "11th",
    "12th": "12th",
    "12": "12th",
}

_ALLOWED_HSC_STREAMS = {
    "science": "Science",
    "arts": "Arts",
    "commerce": "Commerce",
    "other": "Other",
}

_ALLOWED_STREAMS = {
    "arts": "Arts",
    "commerce": "Commerce",
    "science": "Science",
    "law": "Law",
    "education": "Education",
    "other": "Other",
}

# Structured course code -> (level, types, canonical_courses, derived_stream)
# types[0] preserves backward compatibility with scalar course_type checks until Step 3.
COURSE_MAP = {
    # School (do not assume 11th vs 12th from the combined option)
    'School-11-12':     ('School', ('School',), (), None),
    # UG - Technical
    'UG-BE-BTech':      ('UG', ('Technical',), ('BE/BTech',), None),
    'UG-BArch':         ('UG', ('Technical',), ('BArch',), None),
    'UG-BPharm':        ('UG', ('Technical',), ('BPharm',), None),
    'UG-BCA':           ('UG', ('Technical',), ('BCA',), None),
    'UG-BBA':           ('UG', ('Technical',), ('BBA',), None),
    # UG - Professional / Medical / Agriculture
    'UG-MBBS':          ('UG', ('Professional', 'Medical'), ('MBBS',), None),
    'UG-BDS':           ('UG', ('Professional', 'Medical'), ('BDS',), None),
    'UG-BAMS':          ('UG', ('Professional', 'Medical'), ('BAMS',), None),
    'UG-BHMS':          ('UG', ('Professional', 'Medical'), ('BHMS',), None),
    'UG-BUMS':          ('UG', ('Professional', 'Medical'), ('BUMS',), None),
    'UG-BPT':           ('UG', ('Professional', 'Medical'), ('BPTH',), None),
    'UG-BSc-Nursing':   ('UG', ('Professional', 'Medical'), ('BSc Nursing',), None),
    'UG-PB-BSc-Nursing': ('UG', ('Professional', 'Medical'), ('PB BSc Nursing',), None),
    'UG-BOTH':          ('UG', ('Professional', 'Medical'), ('BOTH',), None),
    'UG-BPO':           ('UG', ('Professional', 'Medical'), ('BP&O',), None),
    'UG-BASLP':         ('UG', ('Professional', 'Medical'), ('BASLP',), None),
    'UG-BPMT':          ('UG', ('Professional', 'Medical'), ('BPMT',), None),
    'UG-BSc-Agri':      ('UG', ('Professional', 'Agriculture'), ('BSc Agri',), None),
    'UG-LLB':           ('UG', ('Professional',), ('LLB',), 'Law'),
    'UG-BEd':           ('UG', ('Professional',), ('BEd',), 'Education'),
    'UG-Other-Prof':    ('UG', ('Professional',), (), None),
    # UG - Non-Professional / Science
    'UG-BA':            ('UG', ('Non-Professional',), ('BA',), 'Arts'),
    'UG-BCom':          ('UG', ('Non-Professional',), ('BCom',), 'Commerce'),
    'UG-BSc':           ('UG', ('Non-Professional', 'Science'), ('BSc',), 'Science'),
    'UG-BFA':           ('UG', ('Non-Professional',), ('BFA',), None),
    'UG-BJMC':          ('UG', ('Non-Professional',), ('BJMC',), None),
    'UG-Other-NonProf': ('UG', ('Non-Professional',), (), None),
    # PG - Technical
    'PG-ME-MTech':      ('PG', ('Technical',), ('ME/MTech',), None),
    'PG-MPharm':        ('PG', ('Technical',), ('MPharm',), None),
    'PG-MCA':           ('PG', ('Technical',), ('MCA',), None),
    'PG-MBA':           ('PG', ('Technical',), ('MBA',), None),
    # PG - Professional / Medical
    'PG-MD-MS':         ('PG', ('Professional', 'Medical'), ('MD', 'MS'), None),
    'PG-MSc-Nursing':   ('PG', ('Professional', 'Medical'), ('MSc Nursing',), None),
    'PG-LLM':           ('PG', ('Professional',), ('LLM',), 'Law'),
    'PG-Other-Prof':    ('PG', ('Professional',), (), None),
    # PG - Non-Professional / Science
    'PG-MA':            ('PG', ('Non-Professional',), ('MA',), 'Arts'),
    'PG-MCom':          ('PG', ('Non-Professional',), ('MCom',), 'Commerce'),
    'PG-MSc':           ('PG', ('Non-Professional', 'Science'), ('MSc',), 'Science'),
    'PG-Other-NonProf': ('PG', ('Non-Professional',), (), None),
    # Diploma
    'Diploma-Engg':     ('Diploma', ('Technical',), ('Diploma Engg',), None),
    'Diploma-Pharm':    ('Diploma', ('Technical',), ('Diploma Pharm',), None),
    'Diploma-Hotel':    ('Diploma', ('Technical',), ('Diploma Hotel',), None),
    'Diploma-Other':    ('Diploma', ('Technical',), (), None),
    # ITI
    'ITI':              ('ITI', ('Vocational',), ('ITI',), None),
    # PhD / Research
    'PhD-Tech':         ('PhD', ('Technical', 'Research'), (), None),
    'PhD-Prof':         ('PhD', ('Professional', 'Research'), (), None),
    'PhD-NonProf':      ('PhD', ('Non-Professional', 'Research'), (), None),
}

# Inactive course-to-directorate metadata (Phase 2 Step 2B).
# Kept strictly separate from COURSE_MAP and NOT used for eligibility filtering yet.
# Distinguishes:
#   - "confirmed": single governing directorate confirmed in inspected GR / official evidence
#   - "multi_ambiguous": multiple possible directorates (NOT proof of a match)
#   - "partial_portal_only": listed on MahaDBT 1.0 directorate page, not enumerated in inspected GR rows
#   - "unverified": known course code whose governing authority is not yet GR-verified (needs_exact_course=False)
#   - "generic_ambiguous": generic/combined option needing exact course identification (needs_exact_course=True)
COURSE_DIRECTORATE_MAP = {
    # Confirmed single-directorate (23)
    'UG-BE-BTech': {
        'directorates': ('DTE',),
        'evidence_status': 'confirmed',
        'needs_institution_info': False,
        'needs_exact_course': False,
        'additional_info_needed': (),
        'note': '12.pdf App. A Sr. 258-328; App. B Sr. 118-119, 121-127 (DTE).',
    },
    'UG-BArch': {
        'directorates': ('DTE',),
        'evidence_status': 'confirmed',
        'needs_institution_info': False,
        'needs_exact_course': False,
        'additional_info_needed': (),
        'note': '12.pdf App. A Sr. 251-252; App. B Sr. 120 (DTE).',
    },
    'UG-BPharm': {
        'directorates': ('DTE',),
        'evidence_status': 'confirmed',
        'needs_institution_info': False,
        'needs_exact_course': False,
        'additional_info_needed': (),
        'note': '12.pdf App. A Sr. 397 (DTE); 24.pdf p. 5 adds Pharm.D. Sr. 397A (DTE).',
    },
    'UG-MBBS': {
        'directorates': ('DMER',),
        'evidence_status': 'confirmed',
        'needs_institution_info': False,
        'needs_exact_course': False,
        'additional_info_needed': (),
        'note': '12.pdf App. A Sr. 406 (DMER); MahaDBT 1.0 Schemes 25-28, 44.',
    },
    'UG-BDS': {
        'directorates': ('DMER',),
        'evidence_status': 'confirmed',
        'needs_institution_info': False,
        'needs_exact_course': False,
        'additional_info_needed': (),
        'note': '12.pdf App. A Sr. 408 (DMER); MahaDBT 1.0 Schemes 25-28, 44.',
    },
    'UG-BPT': {
        'directorates': ('DMER',),
        'evidence_status': 'confirmed',
        'needs_institution_info': False,
        'needs_exact_course': False,
        'additional_info_needed': (),
        'note': '12.pdf App. A Sr. 407 (DMER); MahaDBT 1.0 Schemes 26-28, 44.',
    },
    'UG-BSc-Nursing': {
        'directorates': ('DMER',),
        'evidence_status': 'confirmed',
        'needs_institution_info': False,
        'needs_exact_course': False,
        'additional_info_needed': (),
        'note': '12.pdf App. A Sr. 409 (DMER); MahaDBT 1.0 Schemes 26-28, 44.',
    },
    'UG-BSc-Agri': {
        'directorates': ('MCAER',),
        'evidence_status': 'confirmed',
        'needs_institution_info': False,
        'needs_exact_course': False,
        'additional_info_needed': (),
        'note': '12.pdf App. A Sr. 4 & App. B Sr. 12 (Agriculture); 25.pdf pp. 1-2 & 88.pdf p. 8 cl. 7 (MCAER).',
    },
    'UG-LLB': {
        'directorates': ('DHE',),
        'evidence_status': 'confirmed',
        'needs_institution_info': False,
        'needs_exact_course': False,
        'additional_info_needed': (),
        'note': '12.pdf App. A Sr. 228-229, 246; App. B Sr. 82, 84 (DHE).',
    },
    'UG-BA': {
        'directorates': ('DHE',),
        'evidence_status': 'confirmed',
        'needs_institution_info': False,
        'needs_exact_course': False,
        'additional_info_needed': (),
        'note': '12.pdf App. A Sr. 50, 83-104; App. B Sr. 39, 44, 52-53, 63, 65, 86 (DHE).',
    },
    'UG-BCom': {
        'directorates': ('DHE',),
        'evidence_status': 'confirmed',
        'needs_institution_info': False,
        'needs_exact_course': False,
        'additional_info_needed': (),
        'note': '12.pdf App. A Sr. 111-117; App. B Sr. 43, 54-55, 59 (DHE).',
    },
    'UG-BSc': {
        'directorates': ('DHE',),
        'evidence_status': 'confirmed',
        'needs_institution_info': True,
        'needs_exact_course': False,
        'additional_info_needed': ('university_affiliation', 'institution_authority'),
        'note': '12.pdf App. A Sr. 170-203, 248 & App. B (DHE); excludes Agri/Nursing/allied courses.',
    },
    'UG-BJMC': {
        'directorates': ('DHE',),
        'evidence_status': 'confirmed',
        'needs_institution_info': False,
        'needs_exact_course': False,
        'additional_info_needed': (),
        'note': '12.pdf App. A Sr. 97, 100-101 (DHE).',
    },
    'PG-MPharm': {
        'directorates': ('DTE',),
        'evidence_status': 'confirmed',
        'needs_institution_info': False,
        'needs_exact_course': False,
        'additional_info_needed': (),
        'note': '12.pdf App. B Sr. 103-114, 116-117 (DTE).',
    },
    'PG-MCA': {
        'directorates': ('DTE',),
        'evidence_status': 'confirmed',
        'needs_institution_info': False,
        'needs_exact_course': False,
        'additional_info_needed': (),
        'note': '12.pdf App. A Sr. 401-402 (DTE).',
    },
    'PG-MBA': {
        'directorates': ('DTE',),
        'evidence_status': 'confirmed',
        'needs_institution_info': True,
        'needs_exact_course': False,
        'additional_info_needed': ('institution_authority', 'specialization_scope'),
        'note': '12.pdf App. A Sr. 391-395 (DTE); excludes MBA (Agriculture) at Sr. 12 (MCAER/Agriculture).',
    },
    'PG-LLM': {
        'directorates': ('DHE',),
        'evidence_status': 'confirmed',
        'needs_institution_info': False,
        'needs_exact_course': False,
        'additional_info_needed': (),
        'note': '12.pdf App. A Sr. 230-238 (DHE).',
    },
    'PG-MA': {
        'directorates': ('DHE',),
        'evidence_status': 'confirmed',
        'needs_institution_info': False,
        'needs_exact_course': False,
        'additional_info_needed': (),
        'note': '12.pdf App. A Sr. 26-49, 51-82; App. B Sr. 27-37 (DHE).',
    },
    'PG-MCom': {
        'directorates': ('DHE',),
        'evidence_status': 'confirmed',
        'needs_institution_info': False,
        'needs_exact_course': False,
        'additional_info_needed': (),
        'note': '12.pdf App. A Sr. 108-110 (DHE).',
    },
    'PG-MSc': {
        'directorates': ('DHE',),
        'evidence_status': 'confirmed',
        'needs_institution_info': True,
        'needs_exact_course': False,
        'additional_info_needed': ('university_affiliation', 'institution_authority'),
        'note': '12.pdf App. A Sr. 18-25, 119-169 (DHE, incl. Genetic/Drug Chem.); excludes MSc Agri/Dairy.',
    },
    'Diploma-Engg': {
        'directorates': ('DTE',),
        'evidence_status': 'confirmed',
        'needs_institution_info': False,
        'needs_exact_course': False,
        'additional_info_needed': (),
        'note': '12.pdf App. A Sr. 329-389; App. B Sr. 96-100 (DTE).',
    },
    'Diploma-Pharm': {
        'directorates': ('DTE',),
        'evidence_status': 'confirmed',
        'needs_institution_info': False,
        'needs_exact_course': False,
        'additional_info_needed': (),
        'note': '12.pdf App. A Sr. 398 (DTE).',
    },
    'Diploma-Hotel': {
        'directorates': ('DTE',),
        'evidence_status': 'confirmed',
        'needs_institution_info': False,
        'needs_exact_course': False,
        'additional_info_needed': (),
        'note': '12.pdf App. B Sr. 101-102 (DTE).',
    },
    # Multiple possible directorates — NOT proof of a match (6)
    'School-11-12': {
        'directorates': ('School Education', 'Skill Development'),
        'evidence_status': 'multi_ambiguous',
        'needs_institution_info': True,
        'needs_exact_course': True,
        'additional_info_needed': ('exact_track_or_stream', 'institution_authority'),
        'note': '12.pdf App. B Sr. 132-137 (School Education) vs. Sr. 146-149 (Skill Development: HSVC/MCVC).',
    },
    'UG-BFA': {
        'directorates': ('DHE', 'DOA'),
        'evidence_status': 'multi_ambiguous',
        'needs_institution_info': True,
        'needs_exact_course': False,
        'additional_info_needed': ('institution_authority', 'university_affiliation'),
        'note': 'Split in 12.pdf App. B: Sr. 38-42, 79-81 (DHE) and Sr. 89-95 (DOA).',
    },
    'UG-BEd': {
        'directorates': ('DHE', 'School Education'),
        'evidence_status': 'multi_ambiguous',
        'needs_institution_info': True,
        'needs_exact_course': True,
        'additional_info_needed': ('exact_course_name', 'institution_authority'),
        'note': 'Dropdown mixes B.Ed (DHE App. A Sr. 214-221) and D.Ed/D.T.Ed (DHE Sr. 209/72 & School Ed Sr. 138-145).',
    },
    'UG-BAMS': {
        'directorates': ('DMER', 'Ayush'),
        'evidence_status': 'multi_ambiguous',
        'needs_institution_info': True,
        'needs_exact_course': False,
        'additional_info_needed': ('governing_directorate', 'university_affiliation'),
        'note': '12.pdf App. A Sr. 403 lists Ayush; MahaDBT 1.0 Schemes 26-28, 44 list under DMER.',
    },
    'UG-BHMS': {
        'directorates': ('DMER', 'Ayush'),
        'evidence_status': 'multi_ambiguous',
        'needs_institution_info': True,
        'needs_exact_course': False,
        'additional_info_needed': ('governing_directorate', 'university_affiliation'),
        'note': '12.pdf App. A Sr. 404 lists Ayush; MahaDBT 1.0 Schemes 26-28, 44 list under DMER.',
    },
    'UG-BUMS': {
        'directorates': ('DMER', 'Ayush'),
        'evidence_status': 'multi_ambiguous',
        'needs_institution_info': True,
        'needs_exact_course': False,
        'additional_info_needed': ('governing_directorate', 'university_affiliation'),
        'note': '12.pdf App. A Sr. 405 lists Ayush; MahaDBT 1.0 Schemes 26-28, 44 list under DMER.',
    },
    # Portal-only / partial evidence (7)
    'UG-PB-BSc-Nursing': {
        'directorates': ('DMER',),
        'evidence_status': 'partial_portal_only',
        'needs_institution_info': True,
        'needs_exact_course': False,
        'additional_info_needed': ('university_affiliation', 'gr_course_confirmation'),
        'note': '12.pdf App. B Sr. 131 (Medical Education, col. 8=*); listed on live Scheme 44 (DMER).',
    },
    'UG-BOTH': {
        'directorates': ('DMER',),
        'evidence_status': 'partial_portal_only',
        'needs_institution_info': True,
        'needs_exact_course': False,
        'additional_info_needed': ('university_affiliation', 'gr_course_confirmation'),
        'note': 'Not enumerated in 12.pdf App. A/B; listed on live Schemes 26-28, 44 (DMER).',
    },
    'UG-BPO': {
        'directorates': ('DMER',),
        'evidence_status': 'partial_portal_only',
        'needs_institution_info': True,
        'needs_exact_course': False,
        'additional_info_needed': ('university_affiliation', 'gr_course_confirmation'),
        'note': 'Not enumerated in 12.pdf App. A/B; listed on live Schemes 26-28 (BP & O), 44 (BP&O).',
    },
    'UG-BASLP': {
        'directorates': ('DMER',),
        'evidence_status': 'partial_portal_only',
        'needs_institution_info': True,
        'needs_exact_course': False,
        'additional_info_needed': ('university_affiliation', 'gr_course_confirmation'),
        'note': 'Not enumerated in 12.pdf App. A/B; listed on live Schemes 26-28, 44 (DMER).',
    },
    'UG-BPMT': {
        'directorates': ('DMER',),
        'evidence_status': 'partial_portal_only',
        'needs_institution_info': True,
        'needs_exact_course': False,
        'additional_info_needed': ('university_affiliation', 'gr_course_confirmation'),
        'note': 'Not enumerated in 12.pdf App. A/B; listed on live Scheme 44 (DMER) only.',
    },
    'PG-MD-MS': {
        'directorates': ('DMER',),
        'evidence_status': 'partial_portal_only',
        'needs_institution_info': True,
        'needs_exact_course': False,
        'additional_info_needed': ('university_affiliation', 'specialty_authority'),
        'note': 'Not in 12.pdf App. A/B; listed in Scheme 25 (PDF/85.pdf unread); excludes Ayush PG.',
    },
    'PG-MSc-Nursing': {
        'directorates': ('DMER',),
        'evidence_status': 'partial_portal_only',
        'needs_institution_info': True,
        'needs_exact_course': False,
        'additional_info_needed': ('university_affiliation', 'gr_course_confirmation'),
        'note': '12.pdf App. B Sr. 130 (Medical Education, col. 8=*); listed on live Scheme 44 (DMER).',
    },
    # Known course with unverified governing authority (4) — NOT missing course_code
    'UG-BCA': {
        'directorates': (),
        'evidence_status': 'unverified',
        'needs_institution_info': True,
        'needs_exact_course': False,
        'additional_info_needed': ('governing_directorate', 'institution_approval_body'),
        'note': 'Not found in 12.pdf App. A/B; verify DTE (AICTE) vs. DHE authority.',
    },
    'UG-BBA': {
        'directorates': (),
        'evidence_status': 'unverified',
        'needs_institution_info': True,
        'needs_exact_course': False,
        'additional_info_needed': ('governing_directorate', 'specialization_scope'),
        'note': 'General BBA/BMS not in 12.pdf App. A/B (BBA Agriculture at Sr. 5 is Agriculture/MCAER).',
    },
    'PG-ME-MTech': {
        'directorates': (),
        'evidence_status': 'unverified',
        'needs_institution_info': False,
        'needs_exact_course': False,
        'additional_info_needed': ('governing_directorate', 'gr_course_confirmation'),
        'note': 'Not explicitly enumerated in 12.pdf App. A/B; verify governing DTE GR list.',
    },
    'ITI': {
        'directorates': (),
        'evidence_status': 'unverified',
        'needs_institution_info': True,
        'needs_exact_course': False,
        'additional_info_needed': ('governing_directorate', 'training_provider_approval'),
        'note': 'Portal-known DVET domain; GRs 81.pdf/82.pdf/86.pdf not verified in this pass.',
    },
    # Generic / combined catch-alls requiring exact course identification (8)
    'UG-Other-Prof': {
        'directorates': (),
        'evidence_status': 'generic_ambiguous',
        'needs_institution_info': True,
        'needs_exact_course': True,
        'additional_info_needed': ('exact_course_name', 'governing_directorate'),
        'note': 'Generic catch-all spanning DTE, DHE, DOA, DMER, Ayush, MCAER, Animal Husbandry/Fisheries.',
    },
    'UG-Other-NonProf': {
        'directorates': (),
        'evidence_status': 'generic_ambiguous',
        'needs_institution_info': True,
        'needs_exact_course': True,
        'additional_info_needed': ('exact_course_name', 'governing_directorate'),
        'note': 'Generic catch-all; cannot safely assign a directorate without exact course name.',
    },
    'PG-Other-Prof': {
        'directorates': (),
        'evidence_status': 'generic_ambiguous',
        'needs_institution_info': True,
        'needs_exact_course': True,
        'additional_info_needed': ('exact_course_name', 'governing_directorate'),
        'note': 'Generic catch-all spanning DTE, DHE, DOA, DMER, Ayush, MCAER, Animal Husbandry/Fisheries.',
    },
    'PG-Other-NonProf': {
        'directorates': (),
        'evidence_status': 'generic_ambiguous',
        'needs_institution_info': True,
        'needs_exact_course': True,
        'additional_info_needed': ('exact_course_name', 'governing_directorate'),
        'note': 'Generic catch-all; MSc Agri/Forestry/Dairy belong to non-DHE departments.',
    },
    'Diploma-Other': {
        'directorates': (),
        'evidence_status': 'generic_ambiguous',
        'needs_institution_info': True,
        'needs_exact_course': True,
        'additional_info_needed': ('exact_course_name', 'governing_directorate'),
        'note': 'Generic catch-all spanning DTE (DMLT/Food Tech), DOA (ATD), DHE, DVET, MCAER, AHDF, School Ed.',
    },
    'PhD-Tech': {
        'directorates': (),
        'evidence_status': 'generic_ambiguous',
        'needs_institution_info': True,
        'needs_exact_course': True,
        'additional_info_needed': ('exact_course_name', 'university_affiliation', 'governing_directorate'),
        'note': 'Not listed in 12.pdf App. A/B; verify governing authority and university/guide rules.',
    },
    'PhD-Prof': {
        'directorates': (),
        'evidence_status': 'generic_ambiguous',
        'needs_institution_info': True,
        'needs_exact_course': True,
        'additional_info_needed': ('exact_course_name', 'university_affiliation', 'governing_directorate'),
        'note': 'Combined label spans Medicine (DMER), Law (DHE), and Pharmacy (DTE).',
    },
    'PhD-NonProf': {
        'directorates': (),
        'evidence_status': 'generic_ambiguous',
        'needs_institution_info': True,
        'needs_exact_course': True,
        'additional_info_needed': ('exact_course_name', 'university_affiliation', 'governing_directorate'),
        'note': 'Not listed in 12.pdf App. A/B; verify Schemes 36 (21.pdf) and 38 (23.pdf).',
    },
}


@student_bp.route('/check_eligibility', methods=['POST'])
def check_eligibility_route():
    if session.get('role') != 'student':
        return jsonify({"success": False, "message": "Unauthorized"}), 403

    raw_json = request.get_json(silent=True)
    if raw_json is None:
        data = {}
    elif isinstance(raw_json, dict):
        data = raw_json
    else:
        return jsonify({"success": False, "message": "Request body must be a JSON object."}), 400

    domicile, domicile_error = _parse_optional_choice(
        data.get("domicile"), _ALLOWED_DOMICILES, "Domicile", "Maharashtra, Outside Maharashtra"
    )
    if domicile_error:
        return jsonify({"success": False, "message": domicile_error}), 400

    caste, caste_error = _parse_optional_choice(
        data.get("caste"), _ALLOWED_CASTES, "Caste category", "SC, ST, OBC, VJNT, SBC, SEBC, EWS, Open"
    )
    if caste_error:
        return jsonify({"success": False, "message": caste_error}), 400

    religion, religion_error = _parse_optional_choice(
        data.get("religion"), _ALLOWED_RELIGIONS, "Religion",
        "Hindu, Muslim, Christian, Buddhist, Jain, Sikh, Parsi, Jew, Other",
    )
    if religion_error:
        return jsonify({"success": False, "message": religion_error}), 400

    gender, gender_error = _parse_optional_choice(
        data.get("gender"), _ALLOWED_GENDERS, "Gender", "Male, Female, Other"
    )
    if gender_error:
        return jsonify({"success": False, "message": gender_error}), 400

    admission_type, admission_type_error = _parse_optional_choice(
        data.get("admission_type"), _ALLOWED_ADMISSION_TYPES, "Admission type", "Regular, CAP"
    )
    if admission_type_error:
        return jsonify({"success": False, "message": admission_type_error}), 400

    applicant_type, applicant_type_error = _parse_optional_choice(
        data.get("applicant_type"), _ALLOWED_APPLICANT_TYPES, "Applicant type", "Day Scholar, Hosteller"
    )
    if applicant_type_error:
        return jsonify({"success": False, "message": applicant_type_error}), 400

    freedom_fighter_relation, freedom_fighter_relation_error = _parse_optional_choice(
        data.get("freedom_fighter_relation"),
        _ALLOWED_FREEDOM_FIGHTER_RELATIONS,
        "Freedom Fighter relationship",
        "Son, Daughter, Wife, Widow, None",
    )
    if freedom_fighter_relation_error:
        return jsonify({"success": False, "message": freedom_fighter_relation_error}), 400

    employment_status, employment_error = _parse_optional_choice(
        data.get("employment_status"), _ALLOWED_EMPLOYMENT_STATUSES,
        "Employment status", "Unemployed, PartTime, FullTime",
    )
    if employment_error:
        return jsonify({"success": False, "message": employment_error}), 400

    disability, disability_error = _parse_optional_bool(
        data.get("disability"), "Disability status"
    )
    if disability_error:
        return jsonify({"success": False, "message": disability_error}), 400

    disability_percentage, dis_pct_error = _parse_optional_percentage(
        data.get("disability_percentage"), "Disability percentage"
    )
    if dis_pct_error:
        return jsonify({"success": False, "message": dis_pct_error}), 400

    percentage, percentage_error = _parse_optional_percentage(
        data.get("percentage"), "Previous year percentage"
    )
    if percentage_error:
        return jsonify({"success": False, "message": percentage_error}), 400

    gap_years, gap_error = _parse_optional_gap_years(data.get("gap_years"))
    if gap_error:
        return jsonify({"success": False, "message": gap_error}), 400

    income_value, income_error = _parse_exact_income(data.get("income"))
    if income_error:
        return jsonify({"success": False, "message": income_error}), 400

    ssc_status, ssc_error = _parse_ssc_status(data.get("ssc_status"))
    if ssc_error:
        return jsonify({"success": False, "message": ssc_error}), 400

    year_value, year_error = _parse_optional_year(data.get("year"))
    if year_error:
        return jsonify({"success": False, "message": year_error}), 400

    current_class, class_error = _parse_optional_choice(
        data.get("current_class"), _ALLOWED_CLASSES, "Current class", "11th, 12th"
    )
    if class_error:
        return jsonify({"success": False, "message": class_error}), 400

    stream_display = "Arts, Commerce, Science, Law, Education, Other"
    stream, stream_error = _parse_optional_choice(
        data.get("stream"), _ALLOWED_STREAMS, "Stream", stream_display
    )
    if stream_error:
        return jsonify({"success": False, "message": stream_error}), 400

    hsc_stream, hsc_stream_error = _parse_optional_choice(
        data.get("hsc_stream"), _ALLOWED_HSC_STREAMS, "HSC stream", "Science, Arts, Commerce, Other"
    )
    if hsc_stream_error:
        return jsonify({"success": False, "message": hsc_stream_error}), 400

    graduation_stream, grad_stream_error = _parse_optional_choice(
        data.get("graduation_stream"), _ALLOWED_STREAMS, "Graduation stream", stream_display
    )
    if grad_stream_error:
        return jsonify({"success": False, "message": grad_stream_error}), 400

    is_dependent, dependent_error = _parse_optional_bool(
        data.get("is_dependent"), "Dependent status"
    )
    if dependent_error:
        return jsonify({"success": False, "message": dependent_error}), 400

    admission_exam_type, adm_exam_error = _parse_optional_choice(
        data.get("admission_exam_type"),
        _ALLOWED_ADMISSION_EXAM_TYPES,
        "Entrance / merit admission basis",
        "CET, NEET, Merit, Other",
    )
    if adm_exam_error:
        return jsonify({"success": False, "message": adm_exam_error}), 400

    parsed_percentages = {}
    for key, label in (
        ("ssc_percentage", "SSC percentage"),
        ("hsc_percentage", "HSC percentage"),
        ("hsc_math_percentage", "HSC Mathematics percentage"),
        ("hsc_physics_percentage", "HSC Physics percentage"),
        ("graduation_percentage", "Graduation percentage"),
    ):
        value, error = _parse_optional_percentage(data.get(key), label)
        if error:
            return jsonify({"success": False, "message": error}), 400
        parsed_percentages[key] = value

    raw_course = data.get("course")
    course_code = raw_course.strip() if isinstance(raw_course, str) and raw_course.strip() else None
    course_meta = COURSE_MAP.get(course_code)
    if course_meta:
        course_level, course_types, canonical_courses, derived_stream = course_meta
    else:
        course_level, course_types, canonical_courses, derived_stream = None, (), (), None

    if derived_stream is not None and stream is not None and stream != derived_stream:
        return jsonify({
            "success": False,
            "message": f"Stream '{stream}' conflicts with the selected course stream '{derived_stream}'."
        }), 400
    effective_stream = derived_stream if derived_stream is not None else stream

    # Generic UG-Other-NonProf carries "Science" only when the student explicitly selects Science.
    if course_code == "UG-Other-NonProf" and effective_stream == "Science":
        course_types = tuple(dict.fromkeys((*course_types, "Science")))

    dir_meta = COURSE_DIRECTORATE_MAP.get(course_code)
    if dir_meta:
        course_directorates = dir_meta["directorates"]
        directorate_evidence_status = dir_meta["evidence_status"]
        directorate_needs_institution_info = dir_meta["needs_institution_info"]
        directorate_needs_exact_course = dir_meta["needs_exact_course"]
        directorate_additional_info_needed = dir_meta["additional_info_needed"]
    else:
        course_directorates = ()
        directorate_evidence_status = None
        directorate_needs_institution_info = False
        directorate_needs_exact_course = False
        directorate_additional_info_needed = ()

    inputs = {
        "domicile":              domicile,
        "caste":                 caste,
        "religion":              religion,
        "income":                income_value,
        "ssc_status":            ssc_status,
        "course_code":           course_code,
        "course_level":          course_level,
        "course_type":           course_types[0] if course_types else None,
        "course_types":          course_types,
        "canonical_courses":     canonical_courses,
        "course_directorates":   course_directorates,
        "directorate_evidence_status": directorate_evidence_status,
        "directorate_needs_institution_info": directorate_needs_institution_info,
        "directorate_needs_exact_course": directorate_needs_exact_course,
        "directorate_additional_info_needed": directorate_additional_info_needed,
        # Strictly backend-derived: never accept from request payload, query params, or form data.
        "institution_authority_verified": False,
        "current_class":         current_class,
        "stream":                effective_stream,
        "admission_type":        admission_type,
        "admission_exam_type":   admission_exam_type,
        "year":                  year_value,
        "percentage":            percentage,
        "ssc_percentage":        parsed_percentages["ssc_percentage"],
        "hsc_percentage":        parsed_percentages["hsc_percentage"],
        "hsc_stream":            hsc_stream,
        "hsc_math_percentage":   parsed_percentages["hsc_math_percentage"],
        "hsc_physics_percentage": parsed_percentages["hsc_physics_percentage"],
        "graduation_stream":     graduation_stream,
        "graduation_percentage": parsed_percentages["graduation_percentage"],
        "gap_years":             gap_years,
        "applicant_type":        applicant_type,
        "is_dependent":          is_dependent,
        "freedom_fighter_relation": freedom_fighter_relation,
        "disability":            disability,
        "disability_percentage": disability_percentage,
        "gender":                gender,
        "employment_status":     employment_status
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