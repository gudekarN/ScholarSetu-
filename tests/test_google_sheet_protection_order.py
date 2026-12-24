"""Focused route tests for fail-closed Google Sheet generation."""
from contextlib import ExitStack
import importlib
import os
from pathlib import Path
import sys
import uuid
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from flask import Flask

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.environ.setdefault("SECRET_KEY", "test-only-secret")
os.environ.setdefault("SUPERADMIN_PASSWORD_HASH", "test-only-hash")

from app.extensions import db
from app.models import (
    College,
    GoogleSheets,
    SheetGenerationRequests,
    SheetInvitations,
    StudentScholarshipData,
    Students,
)
from app.services.google_sheets import verify_protected_range_additions


admin_routes = importlib.import_module("app.routes.admin")


class FakeGoogleClient:
    def __init__(
        self,
        events,
        fail_delete=False,
        fail_share_email=None,
        owner_email="scholarsetu.platform@gmail.com",
    ):
        self.events = events
        self.fail_delete = fail_delete
        self.fail_share_email = fail_share_email
        self.owner_email = owner_email
        self.http_client = SimpleNamespace(request=lambda *args, **kwargs: None)

    def insert_permission(self, spreadsheet_id, email, **kwargs):
        self.events.append(("share_attempt", spreadsheet_id, email, kwargs))
        if email == self.fail_share_email:
            raise RuntimeError("simulated permission failure")
        self.events.append(("share", spreadsheet_id, email, kwargs))

    def list_permissions(self, spreadsheet_id):
        self.events.append(("list_permissions", spreadsheet_id))
        permissions = []
        if self.owner_email:
            permissions.append({
                "id": "owner-permission",
                "type": "user",
                "role": "owner",
                "emailAddress": self.owner_email,
            })
        permissions.extend(
            {
                "id": f"permission-{index}",
                "type": "user",
                "role": event[3].get("role", "writer"),
                "emailAddress": event[2],
            }
            for index, event in enumerate(self.events)
            if event[0] == "share" and event[1] == spreadsheet_id
        )
        return permissions

    def remove_permission(self, spreadsheet_id, permission_id):
        self.events.append(("revoke", spreadsheet_id, permission_id))

    def del_spreadsheet(self, spreadsheet_id):
        self.events.append(("delete", spreadsheet_id))
        if self.fail_delete:
            raise RuntimeError("simulated cleanup failure")


class SheetProtectionOrderTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = Flask(__name__)
        cls.app.config.update(
            SECRET_KEY="test-only-secret",
            SQLALCHEMY_DATABASE_URI="sqlite://",
            SQLALCHEMY_TRACK_MODIFICATIONS=False,
            TESTING=True,
        )
        cls.app.logger.disabled = True
        db.init_app(cls.app)
        cls.app.register_blueprint(admin_routes.admin_bp)

    @classmethod
    def tearDownClass(cls):
        with cls.app.app_context():
            db.session.remove()
            db.engine.dispose()

    def setUp(self):
        self.app_context = self.app.app_context()
        self.app_context.push()
        db.session.remove()
        db.drop_all()
        db.create_all()

        college = College(
            college_name="Protection Test College",
            aishe_code="PROTECTION-TEST",
            secret_key="test-secret",
            district="Test District",
            college_type="Test",
            admin_email="admin@example.test",
            admin_phone="1234567890",
            admin_name="Test Admin",
            password="test-password",
        )
        db.session.add(college)
        db.session.flush()
        self.college_id = college.college_id
        self.students = [
            Students(
                college_id=self.college_id,
                full_name=f"Student {index}",
                email=f"student{index}@example.test",
                password="test-password",
                prn=f"PRN-{index}",
                contact_number="1234567890",
                department="IT" if index == 1 else "Mechanical",
                year="First",
            )
            for index in (1, 2)
        ]
        other_college = College(
            college_name="Other Test College",
            aishe_code="OTHER-PROTECTION-TEST",
            secret_key="other-test-secret",
            district="Other District",
            college_type="Test",
            admin_email="other-admin@example.test",
            admin_phone="1234567891",
            admin_name="Other Admin",
            password="test-password",
        )
        db.session.add(other_college)
        db.session.flush()
        self.other_college_id = other_college.college_id
        self.other_college_student = Students(
            college_id=self.other_college_id,
            full_name="Outside Student",
            email="outside@example.test",
            password="test-password",
            prn="PRN-OUTSIDE",
            contact_number="1234567892",
            department="IT",
            year="First",
        )
        db.session.add_all(self.students + [self.other_college_student])
        db.session.commit()
        self.client = self.app.test_client()
        with self.client.session_transaction() as session:
            session["user_id"] = self.college_id
            session["role"] = "admin"

    def tearDown(self):
        db.session.remove()
        self.app_context.pop()

    def _request(
        self,
        request_key=None,
        department_scope="all",
        department=None,
        extra_json=None,
        sheet_name="Test Sheet",
    ):
        payload = {
            "request_key": request_key or str(uuid.uuid4()),
            "sheet_name": sheet_name,
            "cols": ["Application ID"],
            "department_scope": department_scope,
            "department": department,
        }
        if extra_json:
            payload.update(extra_json)
        return self.client.post(
            "/admin/generate_sheet",
            json=payload,
        )

    def _run_with_google_mocks(
        self,
        events,
        batch_update=None,
        fail_delete=False,
        fail_share_email=None,
        department_scope="all",
        department=None,
        request_key=None,
        owner_email="scholarsetu.platform@gmail.com",
        extra_json=None,
        sheet_name="Test Sheet",
    ):
        google_client = FakeGoogleClient(
            events,
            fail_delete=fail_delete,
            fail_share_email=fail_share_email,
            owner_email=owner_email,
        )
        next_protection_id = 100

        def create_spreadsheet(*args, **kwargs):
            recorded = dict(kwargs)
            if len(args) >= 2:
                recorded["title"] = args[1]
            events.append(("create", recorded))
            return {
                "spreadsheetId": "test-sheet-id",
                "spreadsheetUrl": "https://docs.google.test/sheets/test-sheet-id",
                "sheets": [{"properties": {"sheetId": 7}}],
            }

        def default_batch_update(client, spreadsheet_id, requests):
            nonlocal next_protection_id
            events.append(("batch", requests))
            replies = []
            for request in requests:
                if "addProtectedRange" in request:
                    protected_range = dict(request["addProtectedRange"]["protectedRange"])
                    protected_range["protectedRangeId"] = next_protection_id
                    replies.append({
                        "addProtectedRange": {
                            "protectedRange": protected_range
                        }
                    })
                    next_protection_id += 1
                else:
                    replies.append({})
            return {"replies": replies}

        def record_verification(requests, response, **kwargs):
            verified = verify_protected_range_additions(requests, response, **kwargs)
            events.append(("verify_protections", verified))
            return verified

        def enqueue(app, invitation_ids):
            events.append(("enqueue", tuple(invitation_ids)))
            return True

        with ExitStack() as stack:
            stack.enter_context(patch.object(
                admin_routes, "get_gspread_client", return_value=google_client
            ))
            stack.enter_context(patch.object(
                admin_routes, "create_spreadsheet", side_effect=create_spreadsheet
            ))
            stack.enter_context(patch.object(
                admin_routes,
                "batch_update_spreadsheet",
                side_effect=batch_update or default_batch_update,
            ))
            stack.enter_context(patch.object(
                admin_routes,
                "verify_protected_range_additions",
                side_effect=record_verification,
            ))
            stack.enter_context(patch.object(
                admin_routes, "enqueue_sheet_invitations", side_effect=enqueue
            ))
            response = self._request(
                request_key=request_key,
                department_scope=department_scope,
                department=department,
                extra_json=extra_json,
                sheet_name=sheet_name,
            )
        return response, google_client

    def test_specific_department_filters_rows_permissions_and_invitations(self):
        events = []
        response, _ = self._run_with_google_mocks(
            events,
            department_scope="specific",
            department="IT",
        )

        self.assertEqual(response.status_code, 200)
        share_events = [event for event in events if event[0] == "share"]
        self.assertEqual(
            [event[2] for event in share_events],
            ["admin@example.test", "student1@example.test"],
        )
        self.assertTrue(all(event[3]["perm_type"] == "user" for event in share_events))
        self.assertTrue(all(event[3]["role"] == "writer" for event in share_events))
        self.assertTrue(all(event[3]["notify"] is False for event in share_events))
        self.assertTrue(all(event[3]["with_link"] is False for event in share_events))

        sheet = GoogleSheets.query.filter_by(google_sheet_id="test-sheet-id").one()
        invitations = SheetInvitations.query.filter_by(sheet_id=sheet.sheet_id).all()
        self.assertEqual([invitation.recipient_email for invitation in invitations], [
            "student1@example.test"
        ])
        queued_ids = next(event[1] for event in events if event[0] == "enqueue")
        self.assertEqual(queued_ids, (invitations[0].invitation_id,))

        create_event = next(event for event in events if event[0] == "create")
        self.assertEqual(create_event[1]["row_count"], 2)
        setup_batch = next(event[1] for event in events if event[0] == "batch")
        values_request = next(item["updateCells"] for item in setup_batch if "updateCells" in item)
        student_names = [
            row["values"][1]["userEnteredValue"]["stringValue"]
            for row in values_request["rows"][1:]
        ]
        self.assertEqual(student_names, ["Student 1"])
        self.assertNotIn("Outside Student", student_names)

    def test_all_departments_includes_all_students_from_this_college(self):
        events = []
        response, _ = self._run_with_google_mocks(events)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            [event[2] for event in events if event[0] == "share"],
            ["admin@example.test", "student1@example.test", "student2@example.test"],
        )
        sheet = GoogleSheets.query.filter_by(google_sheet_id="test-sheet-id").one()
        invitations = SheetInvitations.query.filter_by(sheet_id=sheet.sheet_id).all()
        self.assertEqual(
            {invitation.recipient_email for invitation in invitations},
            {"student1@example.test", "student2@example.test"},
        )
        self.assertNotIn("outside@example.test", {
            invitation.recipient_email for invitation in invitations
        })

    def test_protects_only_header_prn_and_full_name_before_sharing_and_replay_is_idempotent(self):
        events = []
        response, _ = self._run_with_google_mocks(events, batch_update=None)

        self.assertEqual(response.status_code, 200)
        admin_share_index = next(
            index for index, event in enumerate(events)
            if event[0] == "share" and event[2] == "admin@example.test"
        )
        setup_batch_index = next(
            index for index, event in enumerate(events)
            if event[0] == "batch" and any("addProtectedRange" in item for item in event[1])
        )
        verification_index = next(
            index for index, event in enumerate(events) if event[0] == "verify_protections"
        )
        first_student_share_index = next(
            index for index, event in enumerate(events)
            if event[0] == "share" and event[2] != "admin@example.test"
        )
        self.assertLess(admin_share_index, setup_batch_index)
        self.assertLess(setup_batch_index, verification_index)
        self.assertLess(verification_index, first_student_share_index)

        setup_batch = events[setup_batch_index][1]
        protected_requests = [
            item["addProtectedRange"] for item in setup_batch if "addProtectedRange" in item
        ]
        self.assertEqual(len(protected_requests), 3)
        protections_by_description = {
            protection["protectedRange"]["description"]: protection["protectedRange"]
            for protection in protected_requests
        }
        self.assertEqual(
            {
                name: protection["range"]
                for name, protection in protections_by_description.items()
            },
            {
                "Header row locked": {
                    "sheetId": 7,
                    "startRowIndex": 0,
                    "endRowIndex": 1,
                },
                "PRN column locked": {
                    "sheetId": 7,
                    "startColumnIndex": 0,
                    "endColumnIndex": 1,
                },
                "Full Name column locked": {
                    "sheetId": 7,
                    "startColumnIndex": 1,
                    "endColumnIndex": 2,
                },
            },
        )
        for protection in protections_by_description.values():
            self.assertFalse(protection["warningOnly"])
            self.assertEqual(protection["editors"]["users"], ["admin@example.test"])
            self.assertEqual(protection["editors"]["groups"], [])
            self.assertFalse(protection["editors"]["domainUsersCanEdit"])
            for student in self.students:
                self.assertNotIn(student.email, protection["editors"]["users"])

        # Ensure no row-wise protections exist beyond the single header row (0..1).
        for protection in protections_by_description.values():
            rng = protection["range"]
            if "startRowIndex" in rng or "endRowIndex" in rng:
                self.assertEqual((rng.get("startRowIndex"), rng.get("endRowIndex")), (0, 1))

        # Custom cells starting at column C, row 2 (zero-indexed row=1, col=2)
        # must not intersect any protected range, while authorized students
        # retain named writer permissions.
        def covers_cell(rng, row_index, col_index):
            row_start = rng.get("startRowIndex", 0)
            row_end = rng.get("endRowIndex", float("inf"))
            col_start = rng.get("startColumnIndex", 0)
            col_end = rng.get("endColumnIndex", float("inf"))
            return row_start <= row_index < row_end and col_start <= col_index < col_end

        for row_index in range(1, len(self.students) + 1):
            for col_index in range(2, 5):
                self.assertFalse(any(
                    covers_cell(protection["range"], row_index, col_index)
                    for protection in protections_by_description.values()
                ))
        self.assertEqual(
            [event[2] for event in events if event[0] == "share"],
            ["admin@example.test", "student1@example.test", "student2@example.test"],
        )
        self.assertFalse(any(
            "updateProtectedRange" in item
            for event in events if event[0] == "batch"
            for item in event[1]
        ))
        share_attempts = [event for event in events if event[0] == "share_attempt"]
        self.assertTrue(share_attempts)
        self.assertTrue(all(event[3]["perm_type"] == "user" for event in share_attempts))
        self.assertTrue(all(event[3]["with_link"] is False for event in share_attempts))
        self.assertFalse(any(event[3]["perm_type"] == "anyone" for event in share_attempts))

        created = response.get_json()
        with ExitStack() as stack:
            stack.enter_context(patch.object(admin_routes, "get_gspread_client"))
            create_mock = stack.enter_context(patch.object(admin_routes, "create_spreadsheet"))
            replay = self.client.post(
                "/admin/generate_sheet",
                json={
                    "request_key": created["request_key"],
                    "sheet_name": "Test Sheet",
                    "cols": ["Application ID"],
                    "department_scope": "all",
                },
            )
        self.assertEqual(replay.status_code, 200)
        self.assertTrue(replay.get_json()["already_created"])
        create_mock.assert_not_called()

    def test_specific_department_never_shares_or_invites_other_departments(self):
        events = []
        response, _ = self._run_with_google_mocks(
            events,
            department_scope="specific",
            department="IT",
        )

        self.assertEqual(response.status_code, 200)
        self.assertNotIn(
            "student2@example.test",
            [event[2] for event in events if event[0] == "share_attempt"],
        )
        sheet = GoogleSheets.query.filter_by(google_sheet_id="test-sheet-id").one()
        invited_emails = {
            invitation.recipient_email
            for invitation in SheetInvitations.query.filter_by(sheet_id=sheet.sheet_id).all()
        }
        self.assertNotIn("student2@example.test", invited_emails)
        self.assertNotIn("outside@example.test", invited_emails)

    def _student_share_events(self, events):
        return [
            event for event in events
            if event[0] in {"share", "share_attempt"} and event[2] != "admin@example.test"
        ]

    def test_protection_api_failure_never_grants_writer_access(self):
        events = []

        def fail_protection_batch(client, spreadsheet_id, requests):
            events.append(("batch", requests))
            raise RuntimeError("simulated protected-range API failure")

        response, _ = self._run_with_google_mocks(events, fail_protection_batch)
        self.assertEqual(response.status_code, 500)
        self.assertFalse(self._student_share_events(events))
        self.assertIn("revoke", [event[0] for event in events])
        self.assertNotIn(
            ("revoke", "test-sheet-id", "owner-permission"),
            events,
        )
        self.assertIn("delete", [event[0] for event in events])

    def test_unconfirmed_protection_reply_never_grants_writer_access(self):
        events = []

        def omit_protection_ids(client, spreadsheet_id, requests):
            events.append(("batch", requests))
            return {"replies": [{} for _ in requests]}

        response, _ = self._run_with_google_mocks(events, omit_protection_ids)
        self.assertEqual(response.status_code, 500)
        self.assertFalse(self._student_share_events(events))
        self.assertIn("delete", [event[0] for event in events])

    def test_mismatched_protection_reply_never_grants_writer_access(self):
        events = []

        def return_wrong_range(client, spreadsheet_id, requests):
            events.append(("batch", requests))
            replies = []
            for request in requests:
                if "addProtectedRange" not in request:
                    replies.append({})
                    continue
                protected_range = dict(request["addProtectedRange"]["protectedRange"])
                protected_range["range"] = {
                    "sheetId": 7,
                    "startColumnIndex": 2,
                    "endColumnIndex": 3,
                }
                protected_range["protectedRangeId"] = 500
                replies.append({
                    "addProtectedRange": {"protectedRange": protected_range}
                })
            return {"replies": replies}

        response, _ = self._run_with_google_mocks(events, return_wrong_range)
        self.assertEqual(response.status_code, 500)
        self.assertFalse(self._student_share_events(events))
        self.assertIn("delete", [event[0] for event in events])

    def test_cleanup_failure_leaves_sheet_private(self):
        events = []

        def fail_protection_batch(client, spreadsheet_id, requests):
            events.append(("batch", requests))
            raise RuntimeError("simulated protected-range API failure")

        response, _ = self._run_with_google_mocks(
            events,
            fail_protection_batch,
            fail_delete=True,
        )
        self.assertEqual(response.status_code, 500)
        self.assertFalse(self._student_share_events(events))
        self.assertIn("delete", [event[0] for event in events])
        request_row = SheetGenerationRequests.query.filter_by(
            college_id=self.college_id
        ).one()
        self.assertEqual(request_row.status, "uncertain")

    def test_partial_share_failure_revokes_granted_users_before_cleanup(self):
        events = []
        response, _ = self._run_with_google_mocks(
            events,
            fail_share_email="student2@example.test",
        )
        self.assertEqual(response.status_code, 500)
        self.assertEqual(len([event for event in events if event[0] == "share"]), 2)
        self.assertEqual(len([event for event in events if event[0] == "revoke"]), 2)
        self.assertNotIn(
            ("revoke", "test-sheet-id", "owner-permission"),
            events,
        )
        self.assertLess(
            max(index for index, event in enumerate(events) if event[0] == "revoke"),
            next(index for index, event in enumerate(events) if event[0] == "delete"),
        )

    def test_invitation_retry_requeues_failed_and_pending_invitations(self):
        sheet = GoogleSheets(
            college_id=self.college_id,
            google_sheet_url="https://docs.google.test/sheets/existing-sheet",
            google_sheet_id="existing-sheet",
            custom_name="Existing",
            columns_json='["Status"]',
            is_active=True,
        )
        db.session.add(sheet)
        db.session.flush()
        failed = SheetInvitations(
            sheet_id=sheet.sheet_id,
            student_id=self.students[0].student_id,
            recipient_email=self.students[0].email,
            status="failed",
            last_error="temporary SMTP failure",
        )
        sent = SheetInvitations(
            sheet_id=sheet.sheet_id,
            student_id=self.students[1].student_id,
            recipient_email=self.students[1].email,
            status="sent",
        )
        db.session.add_all([failed, sent])
        db.session.commit()

        with patch.object(admin_routes, "enqueue_sheet_invitations", return_value=True) as enqueue:
            response = self.client.post(
                "/admin/retry_sheet_invitations",
                json={"sheet_id": sheet.sheet_id},
            )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json()["requeued"], 1)
        enqueue.assert_called_once()
        self.assertEqual(enqueue.call_args.args[1], [failed.invitation_id])
        db.session.refresh(failed)
        db.session.refresh(sent)
        self.assertEqual(failed.status, "pending")
        self.assertEqual(sent.status, "sent")

    def test_manage_listing_rename_copy_link_and_delete_remain_available(self):
        sheet = GoogleSheets(
            college_id=self.college_id,
            google_sheet_url="https://docs.google.test/sheets/existing-sheet",
            google_sheet_id="existing-sheet",
            custom_name="Existing",
            columns_json='["Status"]',
            is_active=True,
        )
        db.session.add(sheet)
        db.session.commit()

        listing = self.client.get("/admin/get_all_sheets")
        self.assertEqual(listing.status_code, 200)
        listing_sheet = listing.get_json()["sheets"][0]
        self.assertEqual(listing_sheet["url"], sheet.google_sheet_url)

        renamed = self.client.post(
            "/admin/rename_sheet",
            json={"sheet_id": sheet.sheet_id, "name": "Renamed"},
        )
        self.assertEqual(renamed.status_code, 200)
        self.assertEqual(renamed.get_json()["name"], "Renamed")

        events = []
        with patch.object(
            admin_routes,
            "get_gspread_client",
            return_value=FakeGoogleClient(events),
        ):
            deleted = self.client.post(
                "/admin/delete_sheet",
                json={"sheet_id": sheet.sheet_id},
            )
        self.assertEqual(deleted.status_code, 200)
        self.assertTrue(deleted.get_json()["drive_deleted"])
        self.assertEqual(events[0][0], "delete")
        db.session.refresh(sheet)
        self.assertFalse(sheet.is_active)

    def test_sync_preview_and_confirmation_remain_available(self):
        sheet = GoogleSheets(
            college_id=self.college_id,
            google_sheet_url="https://docs.google.test/sheets/existing-sheet",
            google_sheet_id="existing-sheet",
            custom_name="Existing",
            columns_json='["Status"]',
            is_active=True,
        )
        db.session.add(sheet)
        db.session.commit()
        values = [
            ["PRN", "FULL NAME", "Status"],
            ["PRN-1", "Student 1", "Approved"],
            ["PRN-2", "Student 2", ""],
            ["PRN-OUTSIDE", "Outside Student", "Review"],
        ]
        worksheet = SimpleNamespace(get_all_values=lambda: values)
        spreadsheet = SimpleNamespace(sheet1=worksheet)
        google_client = SimpleNamespace(open_by_key=lambda key: spreadsheet)

        with patch.object(admin_routes, "get_gspread_client", return_value=google_client):
            preview = self.client.post(
                "/admin/sync_sheet",
                json={"sheet_id": sheet.sheet_id, "mode": "preview"},
            )
            self.assertEqual(preview.status_code, 200)
            self.assertEqual(preview.get_json()["report"]["success_count"], 1)
            self.assertEqual(preview.get_json()["report"]["unmatched"], ["PRN-OUTSIDE"])
            self.assertEqual(
                StudentScholarshipData.query.filter_by(college_id=self.college_id).count(),
                0,
            )

            confirmed = self.client.post(
                "/admin/sync_sheet",
                json={"sheet_id": sheet.sheet_id, "mode": "confirm"},
            )

        self.assertEqual(confirmed.status_code, 200)
        self.assertEqual(confirmed.get_json()["saved"], 1)
        synced_data = StudentScholarshipData.query.filter_by(
            college_id=self.college_id
        ).one()
        self.assertEqual(synced_data.student_id, self.students[0].student_id)
        self.assertEqual(synced_data.extra_data, '{"Status": "Approved"}')
        self.assertIsNotNone(sheet.last_synced)

    def test_protected_range_verifier_rejects_non_owner_editors_and_warning_only(self):
        base_request = [{
            "addProtectedRange": {
                "protectedRange": {
                    "range": {"sheetId": 7, "startRowIndex": 0, "endRowIndex": 1},
                    "description": "Header row locked",
                    "warningOnly": False,
                    "editors": {"users": [], "groups": [], "domainUsersCanEdit": False},
                }
            }
        }]
        bad_variants = [
            {"warningOnly": True, "editors": {"users": [], "groups": [], "domainUsersCanEdit": False}},
            {"warningOnly": False, "editors": {"users": ["student1@example.test"], "groups": [], "domainUsersCanEdit": False}},
            {"warningOnly": False, "editors": {"users": [], "groups": ["group@example.test"], "domainUsersCanEdit": False}},
            {"warningOnly": False, "editors": {"users": [], "groups": [], "domainUsersCanEdit": True}},
        ]
        for variant in bad_variants:
            response = {
                "replies": [{
                    "addProtectedRange": {
                        "protectedRange": {
                            "protectedRangeId": 101,
                            "range": {"sheetId": 7, "startRowIndex": 0, "endRowIndex": 1},
                            "description": "Header row locked",
                            **variant,
                        }
                    }
                }]
            }
            with self.subTest(variant=variant):
                with self.assertRaises(RuntimeError):
                    verify_protected_range_additions(base_request, response)

    def test_protected_range_verifier_allows_owner_and_admin_but_requires_admin(self):
        base_request = [{
            "addProtectedRange": {
                "protectedRange": {
                    "range": {"sheetId": 7, "startRowIndex": 0, "endRowIndex": 1},
                    "description": "Header row locked",
                    "warningOnly": False,
                    "editors": {
                        "users": ["admin@example.test"],
                        "groups": [],
                        "domainUsersCanEdit": False,
                    },
                }
            }
        }]
        ok_response = {
            "replies": [{
                "addProtectedRange": {
                    "protectedRange": {
                        "protectedRangeId": 101,
                        "range": {"sheetId": 7, "startRowIndex": 0, "endRowIndex": 1},
                        "description": "Header row locked",
                        "warningOnly": False,
                        "editors": {
                            "users": ["scholarsetu.platform@gmail.com", "admin@example.test"],
                            "groups": [],
                            "domainUsersCanEdit": False,
                        },
                    }
                }
            }]
        }
        verified = verify_protected_range_additions(
            base_request,
            ok_response,
            allowed_editor_emails={"scholarsetu.platform@gmail.com", "admin@example.test"},
        )
        self.assertEqual(verified, {"Header row locked": 101})

        missing_admin_response = {
            "replies": [{
                "addProtectedRange": {
                    "protectedRange": {
                        "protectedRangeId": 101,
                        "range": {"sheetId": 7, "startRowIndex": 0, "endRowIndex": 1},
                        "description": "Header row locked",
                        "warningOnly": False,
                        "editors": {
                            "users": ["scholarsetu.platform@gmail.com"],
                            "groups": [],
                            "domainUsersCanEdit": False,
                        },
                    }
                }
            }]
        }
        with self.assertRaises(RuntimeError):
            verify_protected_range_additions(
                base_request,
                missing_admin_response,
                allowed_editor_emails={"scholarsetu.platform@gmail.com", "admin@example.test"},
            )

        with_student_response = {
            "replies": [{
                "addProtectedRange": {
                    "protectedRange": {
                        "protectedRangeId": 101,
                        "range": {"sheetId": 7, "startRowIndex": 0, "endRowIndex": 1},
                        "description": "Header row locked",
                        "warningOnly": False,
                        "editors": {
                            "users": ["admin@example.test", "student1@example.test"],
                            "groups": [],
                            "domainUsersCanEdit": False,
                        },
                    }
                }
            }]
        }
        with self.assertRaises(RuntimeError):
            verify_protected_range_additions(
                base_request,
                with_student_response,
                allowed_editor_emails={"scholarsetu.platform@gmail.com", "admin@example.test"},
            )

    def test_admin_email_uses_db_not_request_payload_and_is_excluded_from_outbox(self):
        events = []
        response, _ = self._run_with_google_mocks(
            events,
            department_scope="specific",
            department="IT",
            extra_json={"admin_email": "spoofed@example.test"},
        )
        self.assertEqual(response.status_code, 200)
        shared_emails = [event[2] for event in events if event[0] == "share"]
        self.assertEqual(shared_emails, ["admin@example.test", "student1@example.test"])
        self.assertNotIn("spoofed@example.test", shared_emails)
        sheet = GoogleSheets.query.filter_by(google_sheet_id="test-sheet-id").one()
        invited_emails = {
            invitation.recipient_email
            for invitation in SheetInvitations.query.filter_by(sheet_id=sheet.sheet_id).all()
        }
        self.assertEqual(invited_emails, {"student1@example.test"})
        self.assertNotIn("admin@example.test", invited_emails)
        self.assertNotIn("spoofed@example.test", invited_emails)

    def test_skips_duplicate_admin_share_when_admin_is_already_owner(self):
        events = []
        response, _ = self._run_with_google_mocks(
            events,
            owner_email="admin@example.test",
            department_scope="specific",
            department="IT",
        )
        self.assertEqual(response.status_code, 200)
        shared_emails = [event[2] for event in events if event[0] == "share"]
        self.assertEqual(shared_emails, ["student1@example.test"])

    def test_admin_share_failure_stops_before_protections_or_student_invites(self):
        events = []
        response, _ = self._run_with_google_mocks(
            events,
            fail_share_email="admin@example.test",
        )
        self.assertEqual(response.status_code, 500)
        self.assertFalse(self._student_share_events(events))
        self.assertFalse(any(event[0] == "batch" for event in events))
        self.assertEqual(SheetInvitations.query.count(), 0)
        self.assertIn("delete", [event[0] for event in events])

    def test_student_sharing_admin_email_is_deduplicated_and_not_invited(self):
        self.students[0].email = "Admin@Example.Test"
        db.session.commit()
        events = []
        response, _ = self._run_with_google_mocks(
            events,
            department_scope="specific",
            department="IT",
        )
        self.assertEqual(response.status_code, 200)
        shared_emails = [event[2] for event in events if event[0] == "share"]
        self.assertEqual(shared_emails, ["admin@example.test"])
        self.assertEqual(SheetInvitations.query.count(), 0)

    def test_custom_sheet_name_trimmed_and_used_for_specific_department(self):
        events = []
        response, _ = self._run_with_google_mocks(
            events,
            department_scope="specific",
            department="IT",
            sheet_name="   IT Scholarship Verification 2026   ",
        )
        self.assertEqual(response.status_code, 200)
        create_event = next(event for event in events if event[0] == "create")
        self.assertEqual(create_event[1]["title"], "IT Scholarship Verification 2026")
        sheet = GoogleSheets.query.filter_by(google_sheet_id="test-sheet-id").one()
        self.assertEqual(sheet.custom_name, "IT Scholarship Verification 2026")
        gen_row = SheetGenerationRequests.query.filter_by(college_id=self.college_id).one()
        self.assertEqual(gen_row.sheet_title, "IT Scholarship Verification 2026")

        # Replaying with a different sheet_name for the same request_key must conflict.
        conflict = self.client.post(
            "/admin/generate_sheet",
            json={
                "request_key": response.get_json()["request_key"],
                "sheet_name": "Different Name",
                "cols": ["Application ID"],
                "department_scope": "specific",
                "department": "IT",
            },
        )
        self.assertEqual(conflict.status_code, 409)

    def test_custom_sheet_name_used_for_all_departments(self):
        events = []
        response, _ = self._run_with_google_mocks(
            events,
            department_scope="all",
            sheet_name="  All Dept Scholarship Sheet 2026 ",
        )
        self.assertEqual(response.status_code, 200)
        create_event = next(event for event in events if event[0] == "create")
        self.assertEqual(create_event[1]["title"], "All Dept Scholarship Sheet 2026")
        sheet = GoogleSheets.query.filter_by(google_sheet_id="test-sheet-id").one()
        self.assertEqual(sheet.custom_name, "All Dept Scholarship Sheet 2026")
        gen_row = SheetGenerationRequests.query.filter_by(college_id=self.college_id).one()
        self.assertEqual(gen_row.sheet_title, "All Dept Scholarship Sheet 2026")

    def test_invalid_sheet_name_rejected_before_google_api(self):
        for bad_name in ("", "   ", "\t\n", None, 123, "A" * 101):
            with self.subTest(bad_name=bad_name):
                with patch.object(admin_routes, "get_gspread_client") as get_client:
                    response = self.client.post(
                        "/admin/generate_sheet",
                        json={
                            "request_key": str(uuid.uuid4()),
                            "sheet_name": bad_name,
                            "cols": ["Application ID"],
                            "department_scope": "all",
                        },
                    )
                self.assertEqual(response.status_code, 400)
                self.assertFalse(response.get_json()["success"])
                get_client.assert_not_called()
if __name__ == "__main__":
    unittest.main()
