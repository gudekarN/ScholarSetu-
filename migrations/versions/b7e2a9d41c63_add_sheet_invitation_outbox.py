"""add sheet invitation outbox and generation idempotency

Revision ID: b7e2a9d41c63
Revises: 8794b1fbf2d7
Create Date: 2026-12-24 00:00:00.000000

"""
from alembic import op
import sqlalchemy as sa


revision = "b7e2a9d41c63"
down_revision = "8794b1fbf2d7"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "sheet_generation_requests",
        sa.Column("request_id", sa.Integer(), nullable=False),
        sa.Column("college_id", sa.Integer(), nullable=False),
        sa.Column("request_key", sa.String(length=64), nullable=False),
        sa.Column("payload_hash", sa.String(length=64), nullable=False),
        sa.Column("sheet_title", sa.String(length=300), nullable=False),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column("google_sheet_record_id", sa.Integer(), nullable=True),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["college_id"], ["colleges.college_id"]),
        sa.ForeignKeyConstraint(
            ["google_sheet_record_id"], ["google_sheets.sheet_id"], ondelete="SET NULL"
        ),
        sa.PrimaryKeyConstraint("request_id"),
        sa.UniqueConstraint("college_id", "request_key", name="uq_sheet_generation_college_key")
    )
    op.create_table(
        "sheet_invitations",
        sa.Column("invitation_id", sa.Integer(), nullable=False),
        sa.Column("sheet_id", sa.Integer(), nullable=False),
        sa.Column("student_id", sa.Integer(), nullable=False),
        sa.Column("recipient_email", sa.String(length=200), nullable=False),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column("attempt_count", sa.Integer(), nullable=False),
        sa.Column("last_error", sa.String(length=500), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.Column("sent_at", sa.DateTime(), nullable=True),
        sa.ForeignKeyConstraint(
            ["sheet_id"], ["google_sheets.sheet_id"], ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["student_id"], ["students.student_id"], ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("invitation_id"),
        sa.UniqueConstraint("sheet_id", "student_id", name="uq_sheet_invitation_student")
    )


def downgrade():
    op.drop_table("sheet_invitations")
    op.drop_table("sheet_generation_requests")
