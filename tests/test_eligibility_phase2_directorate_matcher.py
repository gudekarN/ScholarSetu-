"""Focused regression tests for Phase 2 Step 2C directorate matching (Rule 6e)."""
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

from app.routes.student import COURSE_DIRECTORATE_MAP, COURSE_MAP, student_bp
from app.utils import (
    MATCH_STATUS_FAILS_VERIFIED,
    MATCH_STATUS_NEEDS_OFFICIAL_VERIFICATION,
    MATCH_STATUS_NEEDS_STUDENT_INFO,
    MATCH_STATUS_PASSES_VERIFIED,
    evaluate_eligibility_statuses,
)

DATA_PATH = ROOT / "app" / "static" / "data" / "scholarships.json"


def _dir_inputs(code, verified=False):
    meta = COURSE_DIRECTORATE_MAP[code]
    return {
        "course_code": code,
        "course_directorates": meta["directorates"],
        "directorate_evidence_status": meta["evidence_status"],
        "directorate_needs_institution_info": meta["needs_institution_info"],
        "directorate_needs_exact_course": meta["needs_exact_course"],
        "directorate_additional_info_needed": meta["additional_info_needed"],
        "institution_authority_verified": verified,
    }


def _full_profile(code, **overrides):
    level, types, canon, derived = COURSE_MAP[code]
    data = {
        "domicile": "Maharashtra",
        "caste": "Open",
        "religion": "Muslim",
        "gender": "Female",
        "income": 70000,
        "ssc_status": "Pass",
        "employment_status": "Unemployed",
        "course_level": level,
        "course_type": types[0],
        "course_types": types,
        "canonical_courses": canon,
        "current_class": None,
        "stream": derived,
        "admission_type": "CAP",
        "admission_exam_type": "NEET",
        "year": 1,
        "ssc_percentage": 75,
        "hsc_percentage": 75,
        "hsc_stream": "Science",
        "hsc_math_percentage": 75,
        "hsc_physics_percentage": 75,
        "graduation_stream": "Science",
        "graduation_percentage": 75,
        "gap_years": 0,
        "applicant_type": "Hosteller",
        "is_dependent": False,
        "disability": False,
        "disability_percentage": 0,
    }
    data.update(_dir_inputs(code, verified=False))
    data.update(overrides)
    return data


def _synthetic_dir_scheme(dirs, **extra_elig):
    elig = {"eligible_directorates": dirs}
    elig.update(extra_elig)
    return {
        "scheme_id": 9600,
        "name": "Synthetic Directorate Test Scheme",
        "department": "Test",
        "category": "Test",
        "category_label": "Test",
        "selection_type": "standard",
        "eligibility": elig,
    }


class EligibilityPhase2DirectorateMatcherTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.schemes = json.loads(DATA_PATH.read_text(encoding="utf-8"))
        cls.by_id = {s["scheme_id"]: s for s in cls.schemes}
        cls.baseline_5c42946 = json.loads(
            subprocess.check_output(
                ["git", "show", "5c42946:app/static/data/scholarships.json"],
                cwd=str(ROOT),
            ).decode("utf-8")
        )
        cls.app = Flask(__name__)
        cls.app.config["SECRET_KEY"] = "test-only-secret"
        cls.app.register_blueprint(student_bp)

    def _client(self):
        client = self.app.test_client()
        with client.session_transaction() as sess:
            sess["role"] = "student"
            sess["user_id"] = 1
        return client

    def test_all_48_courses_against_five_target_schemes_rule_6e_matrix(self):
        # Active Wave 1 schemes: 23 (DTE), 31 (DHE), 41 (DHE), 43 (DTE)
        # Inactive target scheme: 24 (DTE, DOA)
        active_targets = [23, 31, 41, 43]
        self.assertEqual(len(COURSE_DIRECTORATE_MAP), 48)

        for code, meta in COURSE_DIRECTORATE_MAP.items():
            ev_status = meta["evidence_status"]
            c_dirs = set(meta["directorates"])
            needs_inst = meta["needs_institution_info"]

            # 1. Active schemes: verify exact Rule 6e behavior via real scheme records
            for sid in active_targets:
                scheme = self.by_id[sid]
                s_dirs = set(scheme["eligibility"]["eligible_directorates"])
                res = evaluate_eligibility_statuses(_full_profile(code), [scheme])[0]
                with self.subTest(course=code, scheme_id=sid, ev_status=ev_status):
                    if ev_status == "confirmed":
                        if needs_inst:
                            # UG-BSc, PG-MBA, PG-MSc must NEVER fail or pass Rule 6e without verified authority
                            self.assertNotIn("eligible_directorates", res["failed_verified_rules"])
                            self.assertIn("eligible_directorates", res["unverified_conditions"])
                            self.assertNotEqual(res["match_status"], MATCH_STATUS_PASSES_VERIFIED)
                        elif c_dirs.isdisjoint(s_dirs):
                            self.assertIn("eligible_directorates", res["failed_verified_rules"])
                            self.assertEqual(res["match_status"], MATCH_STATUS_FAILS_VERIFIED)
                        else:
                            self.assertNotIn("eligible_directorates", res["failed_verified_rules"])
                            self.assertNotIn("eligible_directorates", res["unverified_conditions"])
                    elif ev_status == "generic_ambiguous":
                        self.assertNotIn("eligible_directorates", res["failed_verified_rules"])
                        self.assertIn("course_code", res["missing_student_info"])
                        self.assertNotEqual(res["match_status"], MATCH_STATUS_PASSES_VERIFIED)
                    elif ev_status in {"multi_ambiguous", "partial_portal_only", "unverified"}:
                        self.assertNotIn("eligible_directorates", res["failed_verified_rules"])
                        self.assertIn("eligible_directorates", res["unverified_conditions"])
                        self.assertNotEqual(res["match_status"], MATCH_STATUS_PASSES_VERIFIED)
                        if ev_status == "unverified":
                            self.assertNotIn("course_code", res["missing_student_info"])

            # 2. Inactive Scheme 24: must NEVER fail on eligible_directorates for any of the 48 courses
            res_24 = evaluate_eligibility_statuses(_full_profile(code), [self.by_id[24]])[0]
            with self.subTest(course=code, scheme_id=24):
                self.assertNotIn("eligible_directorates", res_24["failed_verified_rules"])
                self.assertIn("eligible_directorates", res_24["unverified_conditions"])

    def test_institution_dependent_courses_never_fail_or_pass_isolated_rule_6e(self):
        dte_scheme = _synthetic_dir_scheme(["DTE"])
        dhe_scheme = _synthetic_dir_scheme(["DHE"])
        for code in ("UG-BSc", "PG-MBA", "PG-MSc"):
            for scheme in (dte_scheme, dhe_scheme):
                with self.subTest(course=code, dirs=scheme["eligibility"]["eligible_directorates"]):
                    res = evaluate_eligibility_statuses(_dir_inputs(code, verified=False), [scheme])[0]
                    self.assertEqual(res["match_status"], MATCH_STATUS_NEEDS_OFFICIAL_VERIFICATION)
                    self.assertEqual(res["failed_verified_rules"], [])
                    self.assertIn("eligible_directorates", res["unverified_conditions"])

        # Only after backend-verified authority is True may disjointness fail
        res_verified_fail = evaluate_eligibility_statuses(
            _dir_inputs("UG-BSc", verified=True), [dte_scheme]
        )[0]
        self.assertEqual(res_verified_fail["match_status"], MATCH_STATUS_FAILS_VERIFIED)
        self.assertEqual(res_verified_fail["failed_verified_rules"], ["eligible_directorates"])

        res_verified_pass = evaluate_eligibility_statuses(
            _dir_inputs("UG-BSc", verified=True), [dhe_scheme]
        )[0]
        self.assertEqual(res_verified_pass["match_status"], MATCH_STATUS_PASSES_VERIFIED)

    def test_missing_directorate_metadata_fails_safely_to_needs_official_verification(self):
        scheme = _synthetic_dir_scheme(["DTE"])
        res = evaluate_eligibility_statuses({"course_code": "UG-MBBS"}, [scheme])[0]
        self.assertEqual(res["match_status"], MATCH_STATUS_NEEDS_OFFICIAL_VERIFICATION)
        self.assertEqual(res["failed_verified_rules"], [])
        self.assertIn("eligible_directorates", res["unverified_conditions"])

    def test_schemes_24_44_45_remain_inactive_and_scheme_40_unchanged(self):
        for sid in (24, 44, 45):
            with self.subTest(inactive_scheme=sid):
                self.assertEqual(
                    self.by_id[sid].get("rule_evidence", {}).get("eligible_directorates"),
                    "needs_official_verification",
                )
                res = evaluate_eligibility_statuses(_full_profile("UG-MBBS"), [self.by_id[sid]])[0]
                self.assertNotIn("eligible_directorates", res["failed_verified_rules"])
                self.assertIn("eligible_directorates", res["unverified_conditions"])

        # Scheme 40 matches baseline 5c42946 except for its Phase 3C.5 verified official_link replacement
        base_40 = next(s for s in self.baseline_5c42946 if s["scheme_id"] == 40)
        expected_40 = json.loads(json.dumps(base_40))
        expected_40["official_link"] = (
            "https://mahadbt.maharashtra.gov.in/SchemeData/SchemeData"
            "?str=E9DDFA703C38E51A1FA3AA7E67D54CF402FD88D88C64949C41EC3238C8545A71"
        )
        self.assertEqual(self.by_id[40], expected_40)

    def test_client_supplied_institution_authority_verified_is_ignored(self):
        client = self._client()
        for code in ("UG-BSc", "PG-MBA", "PG-MSc"):
            with self.subTest(course=code):
                resp = client.post(
                    "/student/check_eligibility?institution_authority_verified=true",
                    json={
                        "domicile": "Maharashtra",
                        "caste": "Open",
                        "religion": "Muslim",
                        "gender": "Female",
                        "income": 70000,
                        "ssc_status": "Pass",
                        "employment_status": "Unemployed",
                        "course": code,
                        "admission_type": "CAP",
                        "year": 1,
                        "gap_years": 0,
                        "applicant_type": "Hosteller",
                        "disability": False,
                        "disability_percentage": 0,
                        "institution_authority_verified": True,
                    },
                )
                self.assertEqual(resp.status_code, 200)
                by_id = {r["scheme_id"]: r for r in resp.get_json()["match_results"]}
                for sid in (23, 31, 41, 43):
                    self.assertNotIn("eligible_directorates", by_id[sid]["failed_verified_rules"])
                    self.assertIn("eligible_directorates", by_id[sid]["unverified_conditions"])

    def test_status_precedence_with_directorate_rules(self):
        # Independent verified failure overrides generic_ambiguous missing course_code
        scheme = _synthetic_dir_scheme(["DTE"], domicile="Maharashtra")
        res_fail = evaluate_eligibility_statuses(
            {**_dir_inputs("UG-Other-Prof"), "domicile": "Outside Maharashtra"},
            [scheme],
        )[0]
        self.assertEqual(res_fail["match_status"], MATCH_STATUS_FAILS_VERIFIED)
        self.assertIn("domicile", res_fail["failed_verified_rules"])
        self.assertIn("course_code", res_fail["missing_student_info"])

        # generic_ambiguous produces needs_student_information when no verified rule fails
        res_miss = evaluate_eligibility_statuses(
            {**_dir_inputs("UG-Other-Prof"), "domicile": "Maharashtra"},
            [scheme],
        )[0]
        self.assertEqual(res_miss["match_status"], MATCH_STATUS_NEEDS_STUDENT_INFO)
        self.assertEqual(res_miss["missing_student_info"], ["course_code"])

    def test_non_activated_schemes_match_5c42946_baseline(self):
        activated = {23, 31, 41, 43}
        for code in ("UG-BE-BTech", "UG-MBBS", "UG-BSc-Agri", "UG-BFA", "UG-BSc", "PG-MBA", "UG-Other-Prof"):
            inp = _full_profile(code)
            old_res = evaluate_eligibility_statuses(inp, self.baseline_5c42946)
            new_res = evaluate_eligibility_statuses(inp, self.schemes)
            for o, n in zip(old_res, new_res):
                if o["scheme_id"] in activated:
                    continue
                if o["scheme_id"] == 37:
                    with self.subTest(course=code, scheme_id=37):
                        # Phase 4C.1: baseline S37 was unverified-only; current adds only
                        # the verified Freedom Fighter relation missing-input requirement.
                        self.assertEqual(
                            o["match_status"],
                            MATCH_STATUS_NEEDS_OFFICIAL_VERIFICATION,
                        )
                        self.assertEqual(o["failed_verified_rules"], [])
                        self.assertEqual(o["missing_student_info"], [])
                        self.assertEqual(
                            o["unverified_conditions"],
                            ["special_condition", "additional_conditions"],
                        )
                        self.assertEqual(
                            n["match_status"], MATCH_STATUS_NEEDS_STUDENT_INFO
                        )
                        self.assertEqual(n["failed_verified_rules"], [])
                        self.assertEqual(
                            n["missing_student_info"], ["freedom_fighter_relation"]
                        )
                        self.assertEqual(
                            n["unverified_conditions"],
                            [
                                "freedom_fighter_1965_broader_scope",
                                "freedom_fighter_1965_income_limit",
                                "freedom_fighter_1990_goa_liberation_extension",
                                "additional_conditions",
                            ],
                        )
                    continue
                with self.subTest(course=code, scheme_id=o["scheme_id"]):
                    self.assertEqual(n["match_status"], o["match_status"])
                    self.assertEqual(n["failed_verified_rules"], o["failed_verified_rules"])
                    self.assertEqual(n["missing_student_info"], o["missing_student_info"])
                    expected_unverified = (
                        [c for c in o["unverified_conditions"] if c != "income_criteria"]
                        if o["scheme_id"] == 45
                        else o["unverified_conditions"]
                    )
                    self.assertEqual(n["unverified_conditions"], expected_unverified)


if __name__ == "__main__":
    unittest.main()
