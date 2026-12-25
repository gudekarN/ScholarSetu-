"""Focused unit tests for Phase 0 eligibility outcomes and evidence safety."""
import json
import os
from pathlib import Path
import sys
import unittest

from flask import Flask

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.environ.setdefault("SECRET_KEY", "test-only-secret")
os.environ.setdefault("SUPERADMIN_PASSWORD_HASH", "test-only-hash")

from app.routes.student import student_bp
from app.utils import (
    MATCH_STATUS_FAILS_VERIFIED,
    MATCH_STATUS_LABELS,
    MATCH_STATUS_NEEDS_OFFICIAL_VERIFICATION,
    MATCH_STATUS_NEEDS_STUDENT_INFO,
    MATCH_STATUS_PASSES_VERIFIED,
    check_eligibility,
    evaluate_eligibility_statuses,
)


def _sample_verified_scheme(**overrides):
    scheme = {
        "scheme_id": 1001,
        "name": "Sample Verified Scheme",
        "department": "Test Department",
        "category": "Test",
        "category_label": "Test",
        "selection_type": "standard",
        "benefits": {},
        "seat_quota": {},
        "incompatible_with": [],
        "compatible_with": [],
        "dependent_on": [],
        "documents_required": [],
        "official_link": "https://mahadbt.maharashtra.gov.in/",
        "eligibility": {
            "domicile": "Maharashtra",
            "caste_categories": ["SC"],
            "course_levels": ["UG"],
            "course_types": ["Technical"],
            "applicant_types": ["Day Scholar", "Hosteller"],
            "admission_types": ["Regular"],
            "income_criteria": {"min": None, "max": 250000},
            "min_previous_percentage": 60,
        },
    }
    scheme.update(overrides)
    return scheme


def _matching_inputs(**overrides):
    inputs = {
        "domicile": "Maharashtra",
        "caste": "SC",
        "religion": "Buddhist",
        "gender": "Male",
        "course_level": "UG",
        "course_type": "Technical",
        "applicant_type": "Day Scholar",
        "admission_type": "Regular",
        "income": 150000,
        "disability": False,
        "disability_percentage": 0,
        "employment_status": "Unemployed",
        "percentage": 75,
        "gap_years": 0,
    }
    inputs.update(overrides)
    return inputs


class EligibilityPhase0Tests(unittest.TestCase):
    def test_fails_verified_rule(self):
        scheme = _sample_verified_scheme()
        result = evaluate_eligibility_statuses(
            _matching_inputs(caste="Open"), [scheme]
        )[0]
        self.assertEqual(result["match_status"], MATCH_STATUS_FAILS_VERIFIED)
        self.assertEqual(result["match_status_label"], "Fails a verified rule")
        self.assertEqual(result["failed_verified_rules"], ["caste_categories"])
        self.assertEqual(check_eligibility(_matching_inputs(caste="Open"), [scheme]), [])

    def test_passes_verified_rules(self):
        scheme = _sample_verified_scheme()
        result = evaluate_eligibility_statuses(_matching_inputs(), [scheme])[0]
        self.assertEqual(result["match_status"], MATCH_STATUS_PASSES_VERIFIED)
        self.assertEqual(result["match_status_label"], "Passes verified rules")
        self.assertEqual(result["failed_verified_rules"], [])
        self.assertEqual(result["missing_student_info"], [])
        self.assertEqual(result["unverified_conditions"], [])
        eligible = check_eligibility(_matching_inputs(), [scheme])
        self.assertEqual(len(eligible), 1)
        self.assertEqual(eligible[0]["match_status"], MATCH_STATUS_PASSES_VERIFIED)

    def test_needs_student_information_when_required_input_missing(self):
        scheme = _sample_verified_scheme()
        result = evaluate_eligibility_statuses(
            _matching_inputs(percentage=None), [scheme]
        )[0]
        self.assertEqual(result["match_status"], MATCH_STATUS_NEEDS_STUDENT_INFO)
        self.assertEqual(result["match_status_label"], "Needs student information")
        self.assertEqual(result["failed_verified_rules"], [])
        self.assertEqual(result["missing_student_info"], ["percentage"])
        self.assertEqual(
            check_eligibility(_matching_inputs(percentage=None), [scheme]),
            [],
        )

    def test_needs_official_verification_for_unverified_conditions_without_filtering(self):
        scheme = _sample_verified_scheme(
            rule_evidence={"min_previous_percentage": "needs_official_verification"}
        )
        # Percentage 30 is below 60, but the rule is unverified so it must NOT fail.
        result = evaluate_eligibility_statuses(
            _matching_inputs(percentage=30), [scheme]
        )[0]
        self.assertEqual(
            result["match_status"], MATCH_STATUS_NEEDS_OFFICIAL_VERIFICATION
        )
        self.assertEqual(
            result["match_status_label"], "Needs official verification"
        )
        self.assertEqual(result["failed_verified_rules"], [])
        self.assertIn("min_previous_percentage", result["unverified_conditions"])
        # Legacy check_eligibility also does not filter on unverified conditions.
        eligible = check_eligibility(_matching_inputs(percentage=30), [scheme])
        self.assertEqual(len(eligible), 1)
        self.assertEqual(
            eligible[0]["match_status"], MATCH_STATUS_NEEDS_OFFICIAL_VERIFICATION
        )

    def test_unverified_conditions_list_skips_rule_even_when_input_missing(self):
        scheme = _sample_verified_scheme(
            unverified_conditions=["income_criteria"]
        )
        result = evaluate_eligibility_statuses(
            _matching_inputs(income=None), [scheme]
        )[0]
        self.assertEqual(
            result["match_status"], MATCH_STATUS_NEEDS_OFFICIAL_VERIFICATION
        )
        self.assertEqual(result["failed_verified_rules"], [])
        self.assertEqual(result["missing_student_info"], [])
        self.assertIn("income_criteria", result["unverified_conditions"])

    def test_verified_failure_takes_precedence_over_unverified_conditions(self):
        scheme = _sample_verified_scheme(
            unverified_conditions=["min_previous_percentage"]
        )
        result = evaluate_eligibility_statuses(
            _matching_inputs(domicile="Outside Maharashtra", percentage=20),
            [scheme],
        )[0]
        self.assertEqual(result["match_status"], MATCH_STATUS_FAILS_VERIFIED)
        self.assertEqual(result["failed_verified_rules"], ["domicile"])
        self.assertIn("min_previous_percentage", result["unverified_conditions"])

    def test_unchecked_json_fields_never_filter_and_mark_needs_official_verification(self):
        scheme = _sample_verified_scheme()
        scheme["eligibility"]["additional_conditions"] = ["Unchecked prose rule"]
        result = evaluate_eligibility_statuses(_matching_inputs(), [scheme])[0]
        self.assertEqual(
            result["match_status"], MATCH_STATUS_NEEDS_OFFICIAL_VERIFICATION
        )
        self.assertEqual(result["failed_verified_rules"], [])
        self.assertIn("additional_conditions", result["unverified_conditions"])

    def test_real_scholarships_json_never_claims_unconditional_pass(self):
        json_path = ROOT / "app" / "static" / "data" / "scholarships.json"
        schemes = json.loads(json_path.read_text(encoding="utf-8"))
        self.assertEqual(len(schemes), 45)
        results = evaluate_eligibility_statuses(_matching_inputs(), schemes)
        self.assertEqual(len(results), 45)
        for item in results:
            self.assertIn(item["match_status"], MATCH_STATUS_LABELS)
            self.assertNotEqual(item["match_status"], MATCH_STATUS_PASSES_VERIFIED)

    def test_student_route_returns_compatible_payload_and_status_summary(self):
        app = Flask(__name__)
        app.config["SECRET_KEY"] = "test-only-secret"
        app.register_blueprint(student_bp)
        client = app.test_client()
        with client.session_transaction() as sess:
            sess["role"] = "student"
            sess["user_id"] = 1

        response = client.post(
            "/student/check_eligibility",
            json={
                "domicile": "Maharashtra",
                "caste": "SC",
                "religion": "Buddhist",
                "gender": "Male",
                "income": 150000,
                "course": "UG-BE-BTech",
                "admission_type": "CAP",
                "year": 2,
                "percentage": 75,
                "gap_years": 0,
                "applicant_type": "Day Scholar",
                "disability": False,
                "disability_percentage": 0,
                "employment_status": "Unemployed",
            },
        )
        self.assertEqual(response.status_code, 200)
        data = response.get_json()
        self.assertTrue(data["success"])
        self.assertIn("eligible_schemes", data)
        self.assertIn("match_results", data)
        self.assertIn("match_status_summary", data)
        self.assertEqual(len(data["match_results"]), 45)
        self.assertEqual(sum(data["match_status_summary"].values()), 45)
        self.assertEqual(set(data["match_status_summary"].keys()), set(MATCH_STATUS_LABELS.keys()))
        # Backward compatibility: eligible_schemes matches non-failing, non-missing entries.
        expected_ids = [
            item["scheme_id"]
            for item in data["match_results"]
            if not item["failed_verified_rules"] and not item["missing_student_info"]
        ]
        self.assertEqual([item["scheme_id"] for item in data["eligible_schemes"]], expected_ids)

    def test_route_rejects_unauthorized_user(self):
        app = Flask(__name__)
        app.config["SECRET_KEY"] = "test-only-secret"
        app.register_blueprint(student_bp)
        client = app.test_client()
        response = client.post("/student/check_eligibility", json={})
        self.assertEqual(response.status_code, 403)


if __name__ == "__main__":
    unittest.main()
