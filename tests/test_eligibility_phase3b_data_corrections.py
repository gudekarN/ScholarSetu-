"""Focused regression tests for Phase 3B.1 verified admission-type corrections (Schemes 23 & 24)."""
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
    evaluate_eligibility_statuses,
)

DATA_PATH = ROOT / "app" / "static" / "data" / "scholarships.json"


def _profile(code="UG-BE-BTech", admission_type="CAP", **overrides):
    level, types, canon, derived = COURSE_MAP[code]
    dir_meta = COURSE_DIRECTORATE_MAP[code]
    data = {
        "domicile": "Maharashtra",
        "caste": "Open",
        "religion": "Hindu",
        "gender": "Male",
        "income": 100000,
        "ssc_status": "Pass",
        "employment_status": "Unemployed",
        "course_code": code,
        "course_level": level,
        "course_type": types[0],
        "course_types": types,
        "canonical_courses": canon,
        "course_directorates": dir_meta["directorates"],
        "directorate_evidence_status": dir_meta["evidence_status"],
        "directorate_needs_institution_info": dir_meta["needs_institution_info"],
        "directorate_needs_exact_course": dir_meta["needs_exact_course"],
        "directorate_additional_info_needed": dir_meta["additional_info_needed"],
        "institution_authority_verified": False,
        "current_class": None,
        "stream": derived,
        "admission_type": admission_type,
        "admission_exam_type": "CET",
        "year": 1,
        "percentage": 75,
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
    data.update(overrides)
    return data


class EligibilityPhase3B1AdmissionTypeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.schemes = json.loads(DATA_PATH.read_text(encoding="utf-8"))
        cls.by_id = {s["scheme_id"]: s for s in cls.schemes}
        cls.baseline_d1b35ee = json.loads(
            subprocess.check_output(
                ["git", "show", "d1b35ee:app/static/data/scholarships.json"],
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

    def test_only_schemes_23_and_24_admission_types_changed_vs_d1b35ee(self):
        self.assertEqual(len(self.schemes), 45)
        self.assertEqual(len(self.baseline_d1b35ee), 45)
        old_by_id = {s["scheme_id"]: s for s in self.baseline_d1b35ee}
        for sid in (23, 24):
            old = old_by_id[sid]
            new = self.by_id[sid]
            self.assertEqual(new["eligibility"]["admission_types"], ["CAP"])
            # Confirm NO other field changed inside Schemes 23 and 24 vs. d1b35ee
            old_copy = json.loads(json.dumps(old))
            old_copy["eligibility"]["admission_types"] = ["CAP"]
            self.assertEqual(new, old_copy)

        # Scheme 24 directorate metadata remains inactive
        self.assertEqual(self.by_id[24]["eligibility"]["eligible_directorates"], ["DTE", "DOA"])
        self.assertEqual(
            self.by_id[24].get("rule_evidence", {}).get("eligible_directorates"),
            "needs_official_verification",
        )

    def test_schemes_23_and_24_accept_cap_reject_regular_and_flag_missing(self):
        for sid in (23, 24):
            scheme = self.by_id[sid]
            with self.subTest(scheme_id=sid, case="CAP"):
                res_cap = evaluate_eligibility_statuses(_profile(admission_type="CAP"), [scheme])[0]
                self.assertNotIn("admission_types", res_cap["failed_verified_rules"])
                self.assertNotIn("admission_type", res_cap["missing_student_info"])
                self.assertEqual(res_cap["match_status"], MATCH_STATUS_NEEDS_OFFICIAL_VERIFICATION)

            with self.subTest(scheme_id=sid, case="Regular"):
                res_reg = evaluate_eligibility_statuses(_profile(admission_type="Regular"), [scheme])[0]
                self.assertEqual(res_reg["match_status"], MATCH_STATUS_FAILS_VERIFIED)
                self.assertEqual(res_reg["failed_verified_rules"], ["admission_types"])

            with self.subTest(scheme_id=sid, case="Missing"):
                res_miss = evaluate_eligibility_statuses(_profile(admission_type=None), [scheme])[0]
                self.assertEqual(res_miss["match_status"], MATCH_STATUS_NEEDS_STUDENT_INFO)
                self.assertIn("admission_type", res_miss["missing_student_info"])

        # End-to-end HTTP route checks
        client = self._client()
        base_payload = {
            "domicile": "Maharashtra",
            "caste": "Open",
            "religion": "Hindu",
            "gender": "Male",
            "income": 100000,
            "employment_status": "Unemployed",
            "course": "UG-BE-BTech",
            "year": 1,
            "gap_years": 0,
            "applicant_type": "Hosteller",
            "disability": False,
            "disability_percentage": 0,
        }
        cap_resp = client.post(
            "/student/check_eligibility",
            json={**base_payload, "admission_type": "CAP"},
        )
        self.assertEqual(cap_resp.status_code, 200)
        cap_by_id = {r["scheme_id"]: r for r in cap_resp.get_json()["match_results"]}
        for sid in (23, 24):
            self.assertNotIn("admission_types", cap_by_id[sid]["failed_verified_rules"])

        reg_resp = client.post(
            "/student/check_eligibility",
            json={**base_payload, "admission_type": "Regular"},
        )
        self.assertEqual(reg_resp.status_code, 200)
        reg_by_id = {r["scheme_id"]: r for r in reg_resp.get_json()["match_results"]}
        for sid in (23, 24):
            self.assertEqual(reg_by_id[sid]["match_status"], MATCH_STATUS_FAILS_VERIFIED)
            self.assertIn("admission_types", reg_by_id[sid]["failed_verified_rules"])

    def test_all_other_43_schemes_match_d1b35ee_baseline(self):
        for adm in ("CAP", "Regular"):
            for caste in ("Open", "VJNT", "SC"):
                inp = _profile(admission_type=adm, caste=caste)
                old_res = evaluate_eligibility_statuses(inp, self.baseline_d1b35ee)
                new_res = evaluate_eligibility_statuses(inp, self.schemes)
                self.assertEqual(len(old_res), 45)
                self.assertEqual(len(new_res), 45)
                for o, n in zip(old_res, new_res):
                    if o["scheme_id"] in (23, 24, 43, 45):
                        continue
                    with self.subTest(adm=adm, caste=caste, scheme_id=o["scheme_id"]):
                        self.assertEqual(n["match_status"], o["match_status"])
                        self.assertEqual(n["failed_verified_rules"], o["failed_verified_rules"])
                        self.assertEqual(n["missing_student_info"], o["missing_student_info"])
                        self.assertEqual(n["unverified_conditions"], o["unverified_conditions"])


class EligibilityPhase3B2Scheme25GapTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.schemes = json.loads(DATA_PATH.read_text(encoding="utf-8"))
        cls.by_id = {s["scheme_id"]: s for s in cls.schemes}
        cls.baseline_9a9e990 = json.loads(
            subprocess.check_output(
                ["git", "show", "9a9e990:app/static/data/scholarships.json"],
                cwd=str(ROOT),
            ).decode("utf-8")
        )

    def test_only_scheme_25_max_gap_years_op_changed_vs_9a9e990(self):
        old_s25 = next(s for s in self.baseline_9a9e990 if s["scheme_id"] == 25)
        new_s25 = self.by_id[25]
        self.assertEqual(new_s25["eligibility"]["max_gap_years"], 2)
        self.assertEqual(new_s25["eligibility"]["max_gap_years_op"], "lt")
        old_copy = json.loads(json.dumps(old_s25))
        old_copy["eligibility"]["max_gap_years_op"] = "lt"
        self.assertEqual(new_s25, old_copy)

    def test_scheme_25_strict_less_than_2_gap_years_boundary(self):
        s25 = self.by_id[25]
        for gap, expected_status, should_fail, should_miss in (
            (0, MATCH_STATUS_NEEDS_OFFICIAL_VERIFICATION, False, False),
            (1, MATCH_STATUS_NEEDS_OFFICIAL_VERIFICATION, False, False),
            (2, MATCH_STATUS_FAILS_VERIFIED, True, False),
            (3, MATCH_STATUS_FAILS_VERIFIED, True, False),
            (None, MATCH_STATUS_NEEDS_STUDENT_INFO, False, True),
        ):
            with self.subTest(gap_years=gap):
                res = evaluate_eligibility_statuses(
                    _profile(code="UG-MBBS", admission_type="Regular", gap_years=gap),
                    [s25],
                )[0]
                self.assertEqual(res["match_status"], expected_status)
                self.assertEqual("max_gap_years" in res["failed_verified_rules"], should_fail)
                self.assertEqual("gap_years" in res["missing_student_info"], should_miss)
                self.assertNotIn("max_gap_years_op", res["unverified_conditions"])

    def test_all_other_44_schemes_match_9a9e990_baseline_including_gap_2(self):
        for gap in (0, 1, 2, 3, None):
            for code in ("UG-BE-BTech", "UG-MBBS", "UG-BA"):
                inp = _profile(code=code, admission_type="CAP", gap_years=gap)
                old_res = evaluate_eligibility_statuses(inp, self.baseline_9a9e990)
                new_res = evaluate_eligibility_statuses(inp, self.schemes)
                self.assertEqual(len(old_res), 45)
                self.assertEqual(len(new_res), 45)
                for o, n in zip(old_res, new_res):
                    if o["scheme_id"] in (25, 43, 45):
                        continue
                    with self.subTest(gap=gap, code=code, scheme_id=o["scheme_id"]):
                        self.assertEqual(n["match_status"], o["match_status"])
                        self.assertEqual(n["failed_verified_rules"], o["failed_verified_rules"])
                        self.assertEqual(n["missing_student_info"], o["missing_student_info"])
                        self.assertEqual(n["unverified_conditions"], o["unverified_conditions"])


class EligibilityPhase3B3Scheme43Tests(unittest.TestCase):
    EXPECTED_S43_URL = (
        "https://mahadbt.maharashtra.gov.in/SchemeData/SchemeData"
        "?str=E9DDFA703C38E51A2C489D8FEE1DE79D3D179EC97AB141825125A9561892EF10"
    )

    @classmethod
    def setUpClass(cls):
        cls.schemes = json.loads(DATA_PATH.read_text(encoding="utf-8"))
        cls.by_id = {s["scheme_id"]: s for s in cls.schemes}
        cls.baseline_3c76917 = json.loads(
            subprocess.check_output(
                ["git", "show", "3c76917:app/static/data/scholarships.json"],
                cwd=str(ROOT),
            ).decode("utf-8")
        )

    def test_only_scheme_43_intended_fields_changed_vs_3c76917(self):
        old_s43 = next(s for s in self.baseline_3c76917 if s["scheme_id"] == 43)
        new_s43 = self.by_id[43]
        old_copy = json.loads(json.dumps(old_s43))
        old_copy["eligibility"]["income_criteria"] = {
            "max": 800000,
            "min": None,
            "max_op": "lte",
        }
        old_copy.pop("rule_evidence", None)
        old_copy["official_link"] = self.EXPECTED_S43_URL
        self.assertEqual(new_s43, old_copy)
        # Scheme 43 has no empty rule_evidence object
        self.assertNotIn("rule_evidence", self.by_id[43])

    def test_scheme_43_official_link_verified_and_differs_from_scheme_44(self):
        s43_url = self.by_id[43]["official_link"]
        s44_url = self.by_id[44]["official_link"]
        self.assertEqual(s43_url, self.EXPECTED_S43_URL)
        self.assertNotEqual(s43_url, s44_url)
        self.assertNotIn("4252E", s43_url)

    def test_scheme_43_income_boundaries_and_missing_income(self):
        s43 = self.by_id[43]
        for income, expected_status, should_fail, should_miss in (
            (799999, MATCH_STATUS_NEEDS_OFFICIAL_VERIFICATION, False, False),
            (800000, MATCH_STATUS_NEEDS_OFFICIAL_VERIFICATION, False, False),
            (800001, MATCH_STATUS_FAILS_VERIFIED, True, False),
            (None, MATCH_STATUS_NEEDS_STUDENT_INFO, False, True),
        ):
            with self.subTest(income=income):
                res = evaluate_eligibility_statuses(
                    _profile(
                        code="UG-BE-BTech",
                        religion="Muslim",
                        admission_type="CAP",
                        income=income,
                    ),
                    [s43],
                )[0]
                self.assertEqual(res["match_status"], expected_status)
                self.assertEqual("income_criteria" in res["failed_verified_rules"], should_fail)
                self.assertEqual("income" in res["missing_student_info"], should_miss)
                self.assertNotIn("income_criteria", res["unverified_conditions"])

    def test_all_other_44_schemes_match_3c76917_baseline(self):
        for income in (799999, 800000, 800001, None):
            for religion in ("Muslim", "Hindu"):
                inp = _profile(
                    code="UG-BE-BTech",
                    religion=religion,
                    admission_type="CAP",
                    income=income,
                )
                old_res = evaluate_eligibility_statuses(inp, self.baseline_3c76917)
                new_res = evaluate_eligibility_statuses(inp, self.schemes)
                self.assertEqual(len(old_res), 45)
                self.assertEqual(len(new_res), 45)
                for o, n in zip(old_res, new_res):
                    if o["scheme_id"] in (43, 45):
                        continue
                    with self.subTest(income=income, religion=religion, scheme_id=o["scheme_id"]):
                        self.assertEqual(n["match_status"], o["match_status"])
                        self.assertEqual(n["failed_verified_rules"], o["failed_verified_rules"])
                        self.assertEqual(n["missing_student_info"], o["missing_student_info"])
                        self.assertEqual(n["unverified_conditions"], o["unverified_conditions"])


class EligibilityPhase3B4Scheme45Tests(unittest.TestCase):
    EXPECTED_S1_URL = (
        "https://mahadbt.maharashtra.gov.in/SchemeData/SchemeData"
        "?str=E9DDFA703C38E51ACE99921E698B1EE85995B38445F14746E1B0DD7E66FFF88B"
    )
    EXPECTED_S45_URL = (
        "https://mahadbt.maharashtra.gov.in/SchemeData/SchemeData"
        "?str=E9DDFA703C38E51A14D02B3B9D1B4C86EFDF20E447AB42D8B9E7FDA684F6DF59"
    )

    @classmethod
    def setUpClass(cls):
        cls.schemes = json.loads(DATA_PATH.read_text(encoding="utf-8"))
        cls.by_id = {s["scheme_id"]: s for s in cls.schemes}
        cls.baseline_96b1faf = json.loads(
            subprocess.check_output(
                ["git", "show", "96b1faf:app/static/data/scholarships.json"],
                cwd=str(ROOT),
            ).decode("utf-8")
        )

    def test_only_scheme_45_intended_fields_changed_vs_96b1faf(self):
        changed_ids = []
        for old, new in zip(self.baseline_96b1faf, self.schemes):
            sid = old["scheme_id"]
            if old != new:
                changed_ids.append(sid)
                old_copy = json.loads(json.dumps(old))
                if sid == 1:
                    # Phase 3C.4 Step B independently verified Scheme 1's official_link correction.
                    old_copy["official_link"] = self.EXPECTED_S1_URL
                else:
                    old_copy["eligibility"]["income_criteria"] = {
                        "max": 800000,
                        "min": None,
                        "max_op": "lte",
                    }
                    old_copy["rule_evidence"].pop("income_criteria", None)
                    old_copy["official_link"] = self.EXPECTED_S45_URL
                self.assertEqual(new, old_copy)
        self.assertEqual(changed_ids, [1, 45])

        # Scheme 43 remains completely unchanged vs. 96b1faf
        old_s43 = next(s for s in self.baseline_96b1faf if s["scheme_id"] == 43)
        self.assertEqual(self.by_id[43], old_s43)

    def test_scheme_45_official_link_and_unverified_course_and_directorate(self):
        s45 = self.by_id[45]
        self.assertEqual(s45["official_link"], self.EXPECTED_S45_URL)
        self.assertNotIn("login/login", s45["official_link"])
        self.assertEqual(
            s45.get("rule_evidence"),
            {
                "course_types": "needs_official_verification",
                "eligible_directorates": "needs_official_verification",
            },
        )

    def test_scheme_45_income_boundaries_and_missing_income(self):
        s45 = self.by_id[45]
        for income, expected_status, should_fail, should_miss in (
            (799999, MATCH_STATUS_NEEDS_OFFICIAL_VERIFICATION, False, False),
            (800000, MATCH_STATUS_NEEDS_OFFICIAL_VERIFICATION, False, False),
            (800001, MATCH_STATUS_FAILS_VERIFIED, True, False),
            (None, MATCH_STATUS_NEEDS_STUDENT_INFO, False, True),
        ):
            with self.subTest(income=income):
                res = evaluate_eligibility_statuses(
                    _profile(
                        code="UG-BSc-Agri",
                        religion="Muslim",
                        admission_type="CAP",
                        income=income,
                    ),
                    [s45],
                )[0]
                self.assertEqual(res["match_status"], expected_status)
                self.assertEqual("income_criteria" in res["failed_verified_rules"], should_fail)
                self.assertEqual("income" in res["missing_student_info"], should_miss)
                self.assertNotIn("income_criteria", res["unverified_conditions"])
                self.assertIn("course_types", res["unverified_conditions"])
                self.assertIn("eligible_directorates", res["unverified_conditions"])

    def test_all_other_44_schemes_match_96b1faf_baseline(self):
        for income in (799999, 800000, 800001, None):
            for religion in ("Muslim", "Hindu"):
                inp = _profile(
                    code="UG-BSc-Agri",
                    religion=religion,
                    admission_type="CAP",
                    income=income,
                )
                old_res = evaluate_eligibility_statuses(inp, self.baseline_96b1faf)
                new_res = evaluate_eligibility_statuses(inp, self.schemes)
                self.assertEqual(len(old_res), 45)
                self.assertEqual(len(new_res), 45)
                for o, n in zip(old_res, new_res):
                    if o["scheme_id"] == 45:
                        continue
                    with self.subTest(income=income, religion=religion, scheme_id=o["scheme_id"]):
                        self.assertEqual(n["match_status"], o["match_status"])
                        self.assertEqual(n["failed_verified_rules"], o["failed_verified_rules"])
                        self.assertEqual(n["missing_student_info"], o["missing_student_info"])
                        self.assertEqual(n["unverified_conditions"], o["unverified_conditions"])


if __name__ == "__main__":
    unittest.main()
