"""Focused regression tests for Phase 4B.2 verified School eligibility (Schemes 1, 7, 8)."""
import json
import os
from pathlib import Path
import subprocess
import sys
import unittest

from flask import Flask

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.environ.setdefault("SECRET_KEY", "test-only-secret")
os.environ.setdefault("SUPERADMIN_PASSWORD_HASH", "test-only-hash")

from app.routes.student import COURSE_MAP, student_bp
from app.utils import (
    MATCH_STATUS_FAILS_VERIFIED,
    MATCH_STATUS_NEEDS_OFFICIAL_VERIFICATION,
    evaluate_eligibility_statuses,
)

DATA_PATH = ROOT / "app" / "static" / "data" / "scholarships.json"
BASELINE_COMMIT = "5efb37b"
SUPPORTED_SCHOOL_SCHEMES = (1, 7, 8)
HELD_SCHOOL_SCHEMES = (2, 12, 13, 16, 17, 18, 19)


def _load_schemes():
    return {
        s["scheme_id"]: s
        for s in json.loads(DATA_PATH.read_text(encoding="utf-8"))
    }


def _baseline_schemes():
    raw = subprocess.check_output(
        ["git", "show", f"{BASELINE_COMMIT}:app/static/data/scholarships.json"],
        cwd=str(ROOT),
    ).decode("utf-8")
    return {s["scheme_id"]: s for s in json.loads(raw)}


def _school_inputs(**overrides):
    level, types, canonical, derived_stream = COURSE_MAP["School-11-12"]
    data = {
        "domicile": "Maharashtra",
        "caste": "SC",
        "religion": "Hindu",
        "gender": "Male",
        "income": 100000,
        "ssc_status": "Pass",
        "employment_status": "Unemployed",
        "course_code": "School-11-12",
        "course_level": level,
        "course_type": types[0] if types else None,
        "course_types": types,
        "canonical_courses": canonical,
        "current_class": "11th",
        "stream": None,
        "admission_type": "Regular",
        "admission_exam_type": None,
        "year": None,
        "ssc_percentage": None,
        "hsc_percentage": None,
        "hsc_stream": None,
        "hsc_math_percentage": None,
        "hsc_physics_percentage": None,
        "graduation_stream": None,
        "graduation_percentage": None,
        "gap_years": 0,
        "applicant_type": "Day Scholar",
        "is_dependent": None,
        "disability": False,
        "disability_percentage": 0,
    }
    data.update(overrides)
    return data


class EligibilityPhase4B2SchoolTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.schemes = _load_schemes()
        cls.baseline = _baseline_schemes()
        cls.app = Flask(__name__)
        cls.app.config["SECRET_KEY"] = "test-only-secret"
        cls.app.register_blueprint(student_bp)

    def _client(self):
        client = self.app.test_client()
        with client.session_transaction() as sess:
            sess["role"] = "student"
            sess["user_id"] = 1
        return client

    def _school_route_payload(self, caste="SC", income=100000, **overrides):
        payload = {
            "domicile": "Maharashtra",
            "caste": caste,
            "religion": "Hindu",
            "gender": "Male",
            "income": income,
            "ssc_status": "Pass",
            "employment_status": "Unemployed",
            "course": "School-11-12",
            "admission_type": "Regular",
            "year": None,
            "current_class": "11th",
            "gap_years": 0,
            "applicant_type": "Day Scholar",
            "disability": False,
            "disability_percentage": 0,
        }
        payload.update(overrides)
        return payload

    def test_only_schemes_1_7_8_gained_school_level_and_type_vs_baseline(self):
        self.assertEqual(len(self.schemes), 45)
        self.assertEqual(set(self.schemes.keys()), set(self.baseline.keys()))
        for sid in sorted(self.schemes):
            current = self.schemes[sid]
            base = self.baseline[sid]
            with self.subTest(scheme_id=sid):
                if sid in SUPPORTED_SCHOOL_SCHEMES:
                    self.assertEqual(
                        current["eligibility"]["course_levels"],
                        base["eligibility"]["course_levels"] + ["School"],
                    )
                    self.assertEqual(
                        current["eligibility"]["course_types"],
                        base["eligibility"]["course_types"] + ["School"],
                    )
                    expected = json.loads(json.dumps(base))
                    expected["eligibility"]["course_levels"].append("School")
                    expected["eligibility"]["course_types"].append("School")
                    self.assertEqual(current, expected)
                elif sid == 37:
                    # Phase 4C.1 verified Freedom Fighter relationship structured rule.
                    expected = json.loads(json.dumps(base))
                    expected["eligibility"]["special_condition"] = None
                    expected["eligibility"]["freedom_fighter_relation"] = {
                        "accepted": ["Son", "Daughter", "Wife", "Widow"],
                        "not_applicable": ["None", "Not applicable"],
                        "display_text": "Applicant must be the Son, Daughter, Wife or Widow of a Freedom Fighter.",
                        "evidence": {
                            "status": "verified",
                            "source": "MahaDBT 1.0 Scheme 37 detail page (Eligibility); GR MIS 1465-H dated 23.11.1965; School Education GR dated 25.10.2004 (PDF/22.pdf)",
                        },
                    }
                    expected["unverified_conditions"] = [
                        "freedom_fighter_1965_broader_scope",
                        "freedom_fighter_1965_income_limit",
                        "freedom_fighter_1990_goa_liberation_extension",
                    ]
                    expected["rule_evidence"] = {
                        "freedom_fighter_relation": "verified",
                        "freedom_fighter_1965_broader_scope": "needs_official_verification",
                        "freedom_fighter_1965_income_limit": "needs_official_verification",
                        "freedom_fighter_1990_goa_liberation_extension": "needs_official_verification",
                    }
                    self.assertEqual(current, expected)
                else:
                    self.assertEqual(current, base)

    def test_held_schemes_have_no_school_level_or_type(self):
        for sid in HELD_SCHOOL_SCHEMES:
            with self.subTest(scheme_id=sid):
                elig = self.schemes[sid]["eligibility"]
                self.assertNotIn("School", elig.get("course_levels", []))
                self.assertNotIn("School", elig.get("course_types", []))

    def test_school_11_12_matches_supported_schemes_1_7_8(self):
        profiles = {
            1: {"caste": "SC", "income": 100000, "applicant_type": "Day Scholar"},
            7: {"caste": "ST", "income": 100000, "applicant_type": "Day Scholar"},
            8: {"caste": "ST", "income": 300000, "applicant_type": "Day Scholar"},
        }
        for sid, overrides in profiles.items():
            for current_class in ("11th", "12th"):
                with self.subTest(scheme_id=sid, current_class=current_class):
                    res = evaluate_eligibility_statuses(
                        _school_inputs(current_class=current_class, **overrides),
                        [self.schemes[sid]],
                    )[0]
                    self.assertEqual(res["failed_verified_rules"], [])
                    self.assertEqual(res["missing_student_info"], [])
                    self.assertNotIn("course_levels", res["failed_verified_rules"])
                    self.assertNotIn("course_types", res["failed_verified_rules"])
                    self.assertEqual(
                        res["match_status"], MATCH_STATUS_NEEDS_OFFICIAL_VERIFICATION
                    )

    def test_unsupported_held_schemes_fail_school_11_12_course_checks(self):
        profiles = {
            2: {"caste": "SC", "income": 300000, "applicant_type": "Day Scholar"},
            12: {"caste": "VJNT", "income": 100000, "applicant_type": "Day Scholar"},
            13: {"caste": "VJNT", "income": 100000, "applicant_type": "Day Scholar"},
            16: {"caste": "OBC", "income": 100000, "applicant_type": "Day Scholar"},
            17: {"caste": "SBC", "income": 100000, "applicant_type": "Day Scholar"},
            18: {"caste": "OBC", "income": 100000, "applicant_type": "Day Scholar"},
            19: {"caste": "SBC", "income": 100000, "applicant_type": "Day Scholar"},
        }
        for sid, overrides in profiles.items():
            for current_class in ("11th", "12th"):
                with self.subTest(scheme_id=sid, current_class=current_class):
                    res = evaluate_eligibility_statuses(
                        _school_inputs(current_class=current_class, **overrides),
                        [self.schemes[sid]],
                    )[0]
                    self.assertEqual(res["match_status"], MATCH_STATUS_FAILS_VERIFIED)
                    self.assertIn("course_levels", res["failed_verified_rules"])
                    self.assertIn("course_types", res["failed_verified_rules"])

    def test_route_school_11_12_reaches_supported_and_rejects_held_schemes(self):
        client = self._client()
        cases = [
            (1, "SC", 100000),
            (7, "ST", 100000),
            (8, "ST", 300000),
        ]
        for sid, caste, income in cases:
            for current_class in ("11th", "12th"):
                with self.subTest(scheme_id=sid, current_class=current_class):
                    resp = client.post(
                        "/student/check_eligibility",
                        json=self._school_route_payload(
                            caste=caste, income=income, current_class=current_class
                        ),
                    )
                    self.assertEqual(resp.status_code, 200)
                    body = resp.get_json()
                    by_id = {
                        r["scheme_id"]: r for r in body["match_results"]
                    }
                    result = by_id[sid]
                    self.assertEqual(result["failed_verified_rules"], [])
                    self.assertEqual(result["missing_student_info"], [])
                    self.assertEqual(
                        result["match_status"],
                        MATCH_STATUS_NEEDS_OFFICIAL_VERIFICATION,
                    )
                    self.assertIn(
                        sid,
                        [item["scheme_id"] for item in body["eligible_schemes"]],
                    )
                    for held_sid in HELD_SCHOOL_SCHEMES:
                        held = by_id[held_sid]
                        self.assertIn(
                            "course_levels", held["failed_verified_rules"]
                        )
                        self.assertIn(
                            "course_types", held["failed_verified_rules"]
                        )

    def test_school_course_map_is_only_school_11_12_and_no_class_restriction_added(self):
        school_codes = [
            code
            for code, meta in COURSE_MAP.items()
            if meta[0] == "School" or "School" in meta[1]
        ]
        self.assertEqual(sorted(school_codes), ["School-11-12"])
        self.assertEqual(
            COURSE_MAP["School-11-12"], ("School", ("School",), (), None)
        )
        for sid in SUPPORTED_SCHOOL_SCHEMES:
            with self.subTest(scheme_id=sid):
                elig = self.schemes[sid]["eligibility"]
                self.assertEqual(elig.get("class_levels"), [])
                self.assertEqual(elig.get("eligible_classes"), [])


if __name__ == "__main__":
    unittest.main()
