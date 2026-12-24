from app.extensions import db
from datetime import datetime

class College(db.Model):
    __tablename__ ="colleges"

    college_id= db.Column(db.Integer, primary_key=True)
    college_name= db.Column(db.String(200), nullable=False)
    aishe_code= db.Column(db.String(200), unique=True, nullable=False)
    secret_key= db.Column(db.String(200), nullable=False)
    district= db.Column(db.String(200), nullable=False)
    college_type= db.Column(db.String(200), nullable=False)
    admin_email= db.Column(db.String(200), nullable=False)
    admin_phone= db.Column(db.String(15), nullable=False)
    admin_name = db.Column(db.String(200), nullable=False)
    password=db.Column(db.String(200), nullable=False)
    status=db.Column(db.Boolean, nullable=False, default=False)
    created_at=db.Column(db.DateTime, default=datetime.utcnow)

class StoryImages(db.Model):
    __tablename__="story_images"

    image_id= db.Column(db.Integer, primary_key=True)
    process= db.Column(db.String(200), nullable=False)
    step_number= db.Column(db.Integer, nullable=False)
    image_path= db.Column(db.String(200), nullable=False)
    caption= db.Column(db.String(200))
    description = db.Column(db.Text, nullable=True)
    method= db.Column(db.String(200))

class ScholarshipData(db.Model):
    __tablename__="scholarship_data"

    scheme_id= db.Column(db.Integer, primary_key=True)
    name= db.Column(db.String(200), nullable=False, unique=True)
    department= db.Column(db.String(200), nullable=False)
    category= db.Column(db.String(200), nullable=False)
    eligibility_json= db.Column(db.Text, nullable=False)
    documents_json= db.Column(db.Text, nullable=False)
    official_link= db.Column(db.String(200), nullable=False)
    updated_at= db.Column(db.DateTime, default=datetime.utcnow)

class SecretKeys(db.Model):
    __tablename__ = "secret_keys"

    key_id      = db.Column(db.Integer, primary_key=True)
    college_name = db.Column(db.String(200), nullable=False)
    aishe_code  = db.Column(db.String(200), nullable=False)
    secret_key  = db.Column(db.String(200), unique=True, nullable=False)
    is_used     = db.Column(db.Boolean, nullable=False, default=False)
    created_at  = db.Column(db.DateTime, default=datetime.utcnow)

class Students(db.Model):
    __tablename__="students"
    __table_args__ = (db.UniqueConstraint('prn', 'college_id'),)

    student_id= db.Column(db.Integer, primary_key=True)
    college_id= db.Column(db.Integer, db.ForeignKey('colleges.college_id'), nullable=False)
    full_name= db.Column(db.String(200), nullable=False)
    email= db.Column(db.String(200), nullable=False, unique=True)
    password= db.Column(db.String(200), nullable=False)
    prn= db.Column(db.String(200), nullable=False)
    contact_number= db.Column(db.String(15), nullable=False)
    department= db.Column(db.String(200), nullable=False)
    year= db.Column(db.String(200), nullable=False)
    is_verified= db.Column(db.Boolean, nullable=False, default=False)
    is_alumni= db.Column(db.Boolean, nullable=False, default=False)
    joined_at= db.Column(db.DateTime, default=datetime.utcnow)

class Notices(db.Model):
    __tablename__="notices"

    notice_id= db.Column(db.Integer, primary_key=True)
    college_id= db.Column(db.Integer, db.ForeignKey('colleges.college_id'), nullable=False)
    title= db.Column(db.String(200), nullable=False)
    content= db.Column(db.Text, nullable=False)
    type= db.Column(db.String(200))
    deadline_date= db.Column(db.DateTime)
    is_active= db.Column(db.Boolean, nullable=False, default=True)
    academic_year= db.Column(db.String(200))
    posted_at= db.Column(db.DateTime, default=datetime.utcnow)

class InviteTokens(db.Model):
    __tablename__="invite_tokens"

    token_id= db.Column(db.Integer, primary_key=True) 
    college_id= db.Column(db.Integer, db.ForeignKey('colleges.college_id'), nullable=False)
    token= db.Column(db.String(200), unique=True, nullable=False)
    is_active= db.Column(db.Boolean, nullable=False, default=True)
    created_at= db.Column(db.DateTime, default=datetime.utcnow)

class Queries(db.Model):
    __tablename__="queries"

    query_id= db.Column(db.Integer, primary_key=True) 
    student_id= db.Column(db.Integer, db.ForeignKey('students.student_id'), nullable=False) 
    college_id= db.Column(db.Integer, db.ForeignKey('colleges.college_id'), nullable=False) 
    question_text= db.Column(db.Text, nullable=False)
    is_answered= db.Column(db.Boolean, nullable=False, default=False)
    posted_at= db.Column(db.DateTime, default=datetime.utcnow)

class EmailVerifications(db.Model):
    __tablename__="email_verifications"

    verify_id= db.Column(db.Integer, primary_key=True) 
    student_id= db.Column(db.Integer, db.ForeignKey('students.student_id'), nullable=False)
    token=  db.Column(db.String(200), nullable=False)
    expires_at= db.Column(db.DateTime)
    is_used= db.Column(db.Boolean, nullable=False, default=False)

class PasswordResets(db.Model):
    __tablename__="password_resets"

    reset_id= db.Column(db.Integer, primary_key=True)
    email= db.Column(db.String(200), nullable=False)
    user_type = db.Column(db.String(20), nullable=False)  # 'admin' or 'student'
    token= db.Column(db.String(200), unique=True, nullable=False)
    expires_at= db.Column(db.DateTime)
    is_used= db.Column(db.Boolean, nullable=False, default=False)
    created_at= db.Column(db.DateTime, default=datetime.utcnow)

class StepReports(db.Model):
    __tablename__="step_reports"

    report_id= db.Column(db.Integer, primary_key=True) 
    student_id= db.Column(db.Integer, db.ForeignKey('students.student_id'), nullable=False) 
    process=  db.Column(db.String(200), nullable=False)
    step_number= db.Column(db.Integer, nullable=False)
    reported_at= db.Column(db.DateTime, default=datetime.utcnow) 

class StudentScholarshipData(db.Model):
    __tablename__="student_scholarship_data"

    record_id= db.Column(db.Integer, primary_key=True) 
    student_id= db.Column(db.Integer, db.ForeignKey('students.student_id'), nullable=False)
    college_id= db.Column(db.Integer, db.ForeignKey('colleges.college_id'), nullable=False)
    application_id=  db.Column(db.String(200), nullable=False)
    category=  db.Column(db.String(200), nullable=False)
    scheme_name=  db.Column(db.String(200), nullable=False)
    application_date=db.Column(db.DateTime)
    status=  db.Column(db.String(200))
    added_via=  db.Column(db.String(200))
    extra_data = db.Column(db.Text, nullable=True)

class QueryReplies(db.Model):
    __tablename__="query_replies"

    reply_id= db.Column(db.Integer, primary_key=True) 
    query_id= db.Column(db.Integer, db.ForeignKey('queries.query_id'), nullable=False)
    responder_id= db.Column(db.Integer, nullable=False)
    is_admin= db.Column(db.Boolean, nullable=False, default=False)
    reply_text=  db.Column(db.Text, nullable=False)
    replied_at= db.Column(db.DateTime, default=datetime.utcnow) 

class NoticeReads(db.Model):
    __tablename__ = "notice_reads"
    __table_args__ = (db.UniqueConstraint('notice_id', 'student_id'),)

    read_id = db.Column(db.Integer, primary_key=True)
    notice_id = db.Column(db.Integer, db.ForeignKey('notices.notice_id'), nullable=False)
    student_id = db.Column(db.Integer, db.ForeignKey('students.student_id'), nullable=False)
    read_at = db.Column(db.DateTime, default=datetime.utcnow)

class GoogleSheets(db.Model):
    __tablename__ = "google_sheets"

    sheet_id = db.Column(db.Integer, primary_key=True)
    college_id = db.Column(db.Integer, db.ForeignKey('colleges.college_id'), nullable=False)
    google_sheet_url = db.Column(db.String(500), nullable=False)
    google_sheet_id = db.Column(db.String(200), nullable=False)
    custom_name = db.Column(db.String(100), nullable=True)
    columns_json = db.Column(db.Text, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    last_synced = db.Column(db.DateTime, nullable=True)
    is_active = db.Column(db.Boolean, nullable=False, default=True)


class SheetGenerationRequests(db.Model):
    __tablename__ = "sheet_generation_requests"
    __table_args__ = (
        db.UniqueConstraint("college_id", "request_key", name="uq_sheet_generation_college_key"),
    )

    request_id = db.Column(db.Integer, primary_key=True)
    college_id = db.Column(db.Integer, db.ForeignKey("colleges.college_id"), nullable=False)
    request_key = db.Column(db.String(64), nullable=False)
    payload_hash = db.Column(db.String(64), nullable=False)
    sheet_title = db.Column(db.String(300), nullable=False)
    status = db.Column(db.String(20), nullable=False, default="creating")
    google_sheet_record_id = db.Column(
        db.Integer, db.ForeignKey("google_sheets.sheet_id", ondelete="SET NULL"), nullable=True
    )
    error_message = db.Column(db.Text, nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    updated_at = db.Column(
        db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False
    )


class SheetInvitations(db.Model):
    __tablename__ = "sheet_invitations"
    __table_args__ = (
        db.UniqueConstraint("sheet_id", "student_id", name="uq_sheet_invitation_student"),
    )

    invitation_id = db.Column(db.Integer, primary_key=True)
    sheet_id = db.Column(
        db.Integer, db.ForeignKey("google_sheets.sheet_id", ondelete="CASCADE"), nullable=False
    )
    student_id = db.Column(
        db.Integer, db.ForeignKey("students.student_id", ondelete="CASCADE"), nullable=False
    )
    recipient_email = db.Column(db.String(200), nullable=False)
    status = db.Column(db.String(20), nullable=False, default="pending")
    attempt_count = db.Column(db.Integer, nullable=False, default=0)
    last_error = db.Column(db.String(500), nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    updated_at = db.Column(
        db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False
    )
    sent_at = db.Column(db.DateTime, nullable=True)
