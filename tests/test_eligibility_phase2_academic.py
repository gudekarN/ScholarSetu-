"""Persistent regression tests for ScholarSetu Phase 2 exact course and academic matching."""
import json
import os
from pathlib import Path
import re
import shutil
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
    MATCH_STATUS_LABELS,
    MATCH_STATUS_NEEDS_OFFICIAL_VERIFICATION,
    MATCH_STATUS_NEEDS_STUDENT_INFO,
    MATCH_STATUS_PASSES_VERIFIED,
    MAX_ANNUAL_INCOME,
    evaluate_eligibility_statuses,
)

DATA_PATH = ROOT / "app" / "static" / "data" / "scholarships.json"
HTML_PATH = ROOT / "app" / "templates" / "student_dashboard.html"
JS_PATH = ROOT / "app" / "static" / "js" / "student-eligibility.js"


def _load_schemes():
    return {
        s["scheme_id"]: s
        for s in json.loads(DATA_PATH.read_text(encoding="utf-8"))
    }


def _course_inputs(code, explicit_stream=None, **overrides):
    level, types, canonical, derived_stream = COURSE_MAP[code]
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
        "course_type": types[0] if types else None,
        "course_types": types,
        "canonical_courses": canonical,
        "current_class": None,
        "stream": derived_stream if derived_stream is not None else explicit_stream,
        "admission_type": "Regular",
        "admission_exam_type": None,
        "year": None,
        "percentage": None,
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


def _synthetic_scheme(elig, **overrides):
    scheme = {
        "scheme_id": 9500,
        "name": "Synthetic Academic Test Scheme",
        "department": "Test Department",
        "category": "Test",
        "category_label": "Test",
        "selection_type": "standard",
        "eligibility": elig,
    }
    scheme.update(overrides)
    return scheme


class EligibilityPhase2AcademicTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.schemes = _load_schemes()
        cls.app = Flask(__name__)
        cls.app.config["SECRET_KEY"] = "test-only-secret"
        cls.app.register_blueprint(student_bp)

    def _client(self):
        client = self.app.test_client()
        with client.session_transaction() as sess:
            sess["role"] = "student"
            sess["user_id"] = 1
        return client

    def _base_route_payload(self, **overrides):
        payload = {
            "domicile": "Maharashtra",
            "caste": "Open",
            "religion": "Hindu",
            "gender": "Male",
            "income": 100000,
            "ssc_status": "Pass",
            "employment_status": "Unemployed",
            "course": "UG-BSc",
            "admission_type": "Regular",
            "year": 1,
            "gap_years": 0,
            "applicant_type": "Day Scholar",
            "disability": False,
            "disability_percentage": 0,
        }
        payload.update(overrides)
        return payload

    # ── 1. Course map parity, exact course matching & ambiguity ──────────────

    def test_all_html_course_options_match_course_map_exactly(self):
        html = HTML_PATH.read_text(encoding="utf-8")
        match = re.search(r'id="elig-course".*?</select>', html, re.S)
        self.assertIsNotNone(match)
        html_codes = [
            code for code in re.findall(r'<option[^>]*value="([^"]*)"', match.group(0))
            if code
        ]
        self.assertEqual(len(html_codes), 48)
        self.assertEqual(len(html_codes), len(set(html_codes)))
        self.assertEqual(set(html_codes), set(COURSE_MAP.keys()))

    def test_verified_medical_course_options_and_nursing_separation(self):
        expected_new = {
            "UG-BOTH": ("UG", ("Professional", "Medical"), ("BOTH",), None),
            "UG-BPO": ("UG", ("Professional", "Medical"), ("BP&O",), None),
            "UG-BASLP": ("UG", ("Professional", "Medical"), ("BASLP",), None),
            "PG-MSc-Nursing": ("PG", ("Professional", "Medical"), ("MSc Nursing",), None),
            "UG-BPMT": ("UG", ("Professional", "Medical"), ("BPMT",), None),
            "UG-PB-BSc-Nursing": ("UG", ("Professional", "Medical"), ("PB BSc Nursing",), None),
        }
        html = HTML_PATH.read_text(encoding="utf-8")
        match = re.search(r'id="elig-course".*?</select>', html, re.S)
        html_codes = set(re.findall(r'<option[^>]*value="([^"]*)"', match.group(0)))
        for code, meta in expected_new.items():
            with self.subTest(course_code=code):
                self.assertIn(code, html_codes)
                self.assertEqual(COURSE_MAP[code], meta)

        # Ophthalmic Assistant and Optometry must NOT be added yet
        lower_html = match.group(0).lower()
        self.assertNotIn("ophthalmic", lower_html)
        self.assertNotIn("opthalmic", lower_html)
        self.assertNotIn("optometry", lower_html)

        # Schemes 26, 27, 28 match BOTH, BP&O and BASLP
        for code in ("UG-BOTH", "UG-BPO", "UG-BASLP"):
            inp = _course_inputs(code, gender="Female", applicant_type="Hosteller", income=100000)
            for sid in (26, 27, 28):
                with self.subTest(match_code=code, scheme_id=sid):
                    res = evaluate_eligibility_statuses(inp, [self.schemes[sid]])[0]
                    self.assertEqual(res["failed_verified_rules"], [])
                    self.assertEqual(res["missing_student_info"], [])

        # Schemes 26, 27, 28 do NOT match MSc Nursing, BPMT or PB BSc Nursing
        for code in ("PG-MSc-Nursing", "UG-BPMT", "UG-PB-BSc-Nursing"):
            inp = _course_inputs(code, gender="Female", applicant_type="Hosteller", income=100000)
            for sid in (26, 27, 28):
                with self.subTest(reject_code=code, scheme_id=sid):
                    res = evaluate_eligibility_statuses(inp, [self.schemes[sid]])[0]
                    self.assertEqual(res["match_status"], MATCH_STATUS_FAILS_VERIFIED)
                    self.assertIn("specific_courses", res["failed_verified_rules"])

        # Scheme 25 stays restricted strictly to MBBS, BDS, MD, MS
        for code in expected_new:
            with self.subTest(s25_reject_code=code):
                res = evaluate_eligibility_statuses(_course_inputs(code), [self.schemes[25]])[0]
                self.assertEqual(res["match_status"], MATCH_STATUS_FAILS_VERIFIED)
                self.assertIn("specific_courses", res["failed_verified_rules"])

        # Scheme 44 remains needs_official_verification for all six courses
        for code in expected_new:
            with self.subTest(s44_code=code):
                res = evaluate_eligibility_statuses(
                    _course_inputs(code, religion="Muslim", admission_exam_type="NEET"),
                    [self.schemes[44]],
                )[0]
                self.assertEqual(res["match_status"], MATCH_STATUS_NEEDS_OFFICIAL_VERIFICATION)
                self.assertEqual(res["failed_verified_rules"], [])
                self.assertIn("course_types", res["unverified_conditions"])
                self.assertIn("allowed_courses", res["unverified_conditions"])

        # BP & O and BP&O normalize consistently without breaking exact matching
        spaced_bpo_scheme = _synthetic_scheme({"specific_courses": ["BP & O"]})
        self.assertEqual(
            evaluate_eligibility_statuses(_course_inputs("UG-BPO"), [spaced_bpo_scheme])[0]["match_status"],
            MATCH_STATUS_PASSES_VERIFIED,
        )
        # Nursing courses remain strictly separate
        bsc_nursing_only = _synthetic_scheme({"specific_courses": ["BSc Nursing"]})
        for other_nursing in ("UG-PB-BSc-Nursing", "PG-MSc-Nursing"):
            self.assertEqual(
                evaluate_eligibility_statuses(_course_inputs(other_nursing), [bsc_nursing_only])[0]["match_status"],
                MATCH_STATUS_FAILS_VERIFIED,
            )

    def test_exact_course_matching_and_no_substring_matching(self):
        # Normalized "B.Sc Nursing" == "BSc Nursing" on Schemes 26–28
        nursing_base = _course_inputs(
            "UG-BSc-Nursing",
            gender="Female",
            applicant_type="Hosteller",
            income=100000,
        )
        for sid in (26, 27, 28):
            with self.subTest(scheme_id=sid):
                res = evaluate_eligibility_statuses(nursing_base, [self.schemes[sid]])[0]
                self.assertEqual(res["failed_verified_rules"], [])
                self.assertEqual(res["missing_student_info"], [])

        # Scheme 25 allows MBBS/BDS/MD/MS only — BAMS and BSc Nursing must fail
        for code in ("UG-BAMS", "UG-BSc-Nursing"):
            res = evaluate_eligibility_statuses(_course_inputs(code), [self.schemes[25]])[0]
            self.assertEqual(res["match_status"], MATCH_STATUS_FAILS_VERIFIED)
            self.assertIn("specific_courses", res["failed_verified_rules"])
        for code in ("UG-MBBS", "UG-BDS", "PG-MD-MS"):
            res = evaluate_eligibility_statuses(_course_inputs(code), [self.schemes[25]])[0]
            self.assertNotIn("specific_courses", res["failed_verified_rules"])

        # Substring must NOT match exact course tokens (e.g., "BS" vs "BSc" / "MS" vs "MSc")
        exact_scheme = _synthetic_scheme({"specific_courses": ["MS"]})
        res_msc = evaluate_eligibility_statuses(_course_inputs("PG-MSc"), [exact_scheme])[0]
        self.assertEqual(res_msc["match_status"], MATCH_STATUS_FAILS_VERIFIED)
        self.assertEqual(res_msc["failed_verified_rules"], ["specific_courses"])

        # Normalization of dots/spaces/case works safely
        dotted_scheme = _synthetic_scheme({"allowed_courses": ["  b.sc.   nursing "]})
        res_norm = evaluate_eligibility_statuses(
            _course_inputs("UG-BSc-Nursing"), [dotted_scheme]
        )[0]
        self.assertEqual(res_norm["match_status"], MATCH_STATUS_PASSES_VERIFIED)

    def test_generic_course_ambiguity_on_schemes_26_27_28(self):
        # UG-Other-Prof has empty canonical_courses -> needs_student_information: ["course_code"],
        # NOT a false course_types failure.
        for sid in (26, 27, 28):
            with self.subTest(scheme_id=sid):
                inp = _course_inputs(
                    "UG-Other-Prof",
                    gender="Female",
                    applicant_type="Hosteller",
                    income=100000,
                )
                res = evaluate_eligibility_statuses(inp, [self.schemes[sid]])[0]
                self.assertEqual(res["match_status"], MATCH_STATUS_NEEDS_STUDENT_INFO)
                self.assertEqual(res["failed_verified_rules"], [])
                self.assertIn("course_code", res["missing_student_info"])

        # Known unrelated UG-LLB must STILL fail verified course checks.
        for sid in (26, 27, 28):
            with self.subTest(disallowed_scheme_id=sid):
                inp = _course_inputs(
                    "UG-LLB",
                    gender="Female",
                    applicant_type="Hosteller",
                    income=100000,
                )
                res = evaluate_eligibility_statuses(inp, [self.schemes[sid]])[0]
                self.assertEqual(res["match_status"], MATCH_STATUS_FAILS_VERIFIED)
                self.assertIn("specific_courses", res["failed_verified_rules"])
                self.assertIn("course_types", res["failed_verified_rules"])

        # Independent verified failure still takes precedence over ambiguous course_code.
        inp_bad_dom = _course_inputs(
            "UG-Other-Prof",
            domicile="Outside Maharashtra",
            gender="Female",
            applicant_type="Hosteller",
        )
        res_bad_dom = evaluate_eligibility_statuses(inp_bad_dom, [self.schemes[26]])[0]
        self.assertEqual(res_bad_dom["match_status"], MATCH_STATUS_FAILS_VERIFIED)
        self.assertIn("domicile", res_bad_dom["failed_verified_rules"])
        self.assertIn("course_code", res_bad_dom["missing_student_info"])

    # ── 2. Course-type matching & "Any" wildcard scoping ─────────────────────

    def test_multi_type_course_map_and_scalar_backward_compatibility(self):
        self.assertEqual(COURSE_MAP["UG-MBBS"][1], ("Professional", "Medical"))
        self.assertEqual(COURSE_MAP["UG-BSc"][1], ("Non-Professional", "Science"))
        self.assertEqual(COURSE_MAP["UG-BSc-Agri"][1], ("Professional", "Agriculture"))
        self.assertIn("Research", COURSE_MAP["PhD-NonProf"][1])
        self.assertEqual(COURSE_MAP["School-11-12"], ("School", ("School",), (), None))

        scheme = _synthetic_scheme({"course_levels": ["UG"], "course_types": ["Medical"]})
        # Multi-type collection matches second type ("Medical")
        res_multi = evaluate_eligibility_statuses(_course_inputs("UG-MBBS"), [scheme])[0]
        self.assertEqual(res_multi["match_status"], MATCH_STATUS_PASSES_VERIFIED)
        # Legacy scalar course_type fallback still works when course_types is omitted
        res_scalar = evaluate_eligibility_statuses(
            {"course_level": "UG", "course_type": "Medical"}, [scheme]
        )[0]
        self.assertEqual(res_scalar["match_status"], MATCH_STATUS_PASSES_VERIFIED)

    def test_any_wildcard_applies_only_to_course_types(self):
        # Scheme 32 has course_types=["Any"], but still enforces course_levels=["UG"],
        # eligible_streams, and min_previous_percentage (HSC >= 60).
        res_pg = evaluate_eligibility_statuses(
            _course_inputs("PG-MA", hsc_percentage=90), [self.schemes[32]]
        )[0]
        self.assertEqual(res_pg["match_status"], MATCH_STATUS_FAILS_VERIFIED)
        self.assertIn("course_levels", res_pg["failed_verified_rules"])

        res_low_hsc = evaluate_eligibility_statuses(
            _course_inputs("UG-BA", hsc_percentage=59.99), [self.schemes[32]]
        )[0]
        self.assertEqual(res_low_hsc["match_status"], MATCH_STATUS_FAILS_VERIFIED)
        self.assertIn("min_previous_percentage", res_low_hsc["failed_verified_rules"])

        # Scheme 29 has course_types=["Any"], still enforces eligible_classes
        res_no_class = evaluate_eligibility_statuses(
            _course_inputs("School-11-12", current_class=None), [self.schemes[29]]
        )[0]
        self.assertEqual(res_no_class["match_status"], MATCH_STATUS_NEEDS_STUDENT_INFO)
        self.assertIn("current_class", res_no_class["missing_student_info"])

    # ── 3. School class matching ─────────────────────────────────────────────

    def test_school_class_matching_and_validation(self):
        # Combined School-11-12 option without current_class must ask for current_class
        for sid in (4, 15, 29):
            with self.subTest(missing_class_scheme=sid):
                caste = "SC" if sid == 4 else ("VJNT" if sid == 15 else "Open")
                inp = _course_inputs(
                    "School-11-12", caste=caste, current_class=None, ssc_percentage=80
                )
                res = evaluate_eligibility_statuses(inp, [self.schemes[sid]])[0]
                self.assertEqual(res["match_status"], MATCH_STATUS_NEEDS_STUDENT_INFO)
                self.assertIn("current_class", res["missing_student_info"])

        # Scheme 4 (SC) & Scheme 15 (VJNT/SBC) have no unverified conditions -> passes_verified_rules
        s4_ok = evaluate_eligibility_statuses(
            _course_inputs("School-11-12", caste="SC", current_class="11th", ssc_percentage=75),
            [self.schemes[4]],
        )[0]
        self.assertEqual(s4_ok["match_status"], MATCH_STATUS_PASSES_VERIFIED)

        s4_low = evaluate_eligibility_statuses(
            _course_inputs("School-11-12", caste="SC", current_class="11th", ssc_percentage=74.99),
            [self.schemes[4]],
        )[0]
        self.assertEqual(s4_low["match_status"], MATCH_STATUS_FAILS_VERIFIED)
        self.assertEqual(s4_low["failed_verified_rules"], ["min_previous_percentage"])

        s15_ok = evaluate_eligibility_statuses(
            _course_inputs("School-11-12", caste="VJNT", current_class="12th", ssc_percentage=75, gap_years=0),
            [self.schemes[15]],
        )[0]
        self.assertEqual(s15_ok["match_status"], MATCH_STATUS_PASSES_VERIFIED)

        s15_gap = evaluate_eligibility_statuses(
            _course_inputs("School-11-12", caste="VJNT", current_class="12th", ssc_percentage=75, gap_years=1),
            [self.schemes[15]],
        )[0]
        self.assertEqual(s15_gap["match_status"], MATCH_STATUS_FAILS_VERIFIED)
        self.assertEqual(s15_gap["failed_verified_rules"], ["max_gap_years"])

        # Route accepts 11th/12th and rejects invalid current_class
        client = self._client()
        bad_cls = client.post(
            "/student/check_eligibility",
            json=self._base_route_payload(course="School-11-12", year=None, current_class="10th"),
        )
        self.assertEqual(bad_cls.status_code, 400)

    # ── 4. Stream matching & authoritative derived_stream ────────────────────

    def test_stream_matching_and_authoritative_derived_stream(self):
        # Scheme 42 allows Arts/Commerce/Science/Law/Education
        for ok_code in ("UG-BA", "UG-BCom", "UG-BSc", "UG-LLB", "UG-BEd"):
            res = evaluate_eligibility_statuses(
                _course_inputs(ok_code, religion="Muslim"), [self.schemes[42]]
            )[0]
            self.assertEqual(res["failed_verified_rules"], [])

        # Missing stream on generic/non-derived course -> needs_student_information
        res_missing = evaluate_eligibility_statuses(
            _course_inputs("UG-BSc-Agri", religion="Muslim", explicit_stream=None),
            [self.schemes[42]],
        )[0]
        self.assertEqual(res_missing["match_status"], MATCH_STATUS_NEEDS_STUDENT_INFO)
        self.assertIn("stream", res_missing["missing_student_info"])

        # Disallowed stream on Scheme 32 (Education not in Arts/Commerce/Science/Law)
        res_bed = evaluate_eligibility_statuses(
            _course_inputs("UG-BEd", hsc_percentage=80), [self.schemes[32]]
        )[0]
        self.assertEqual(res_bed["match_status"], MATCH_STATUS_FAILS_VERIFIED)
        self.assertIn("eligible_streams", res_bed["failed_verified_rules"])

        # Route rejects conflicting explicit stream against derived_stream
        client = self._client()
        conflict = client.post(
            "/student/check_eligibility",
            json=self._base_route_payload(course="UG-BA", stream="Science"),
        )
        self.assertEqual(conflict.status_code, 400)
        self.assertIn("conflicts", conflict.get_json()["message"])

        # Matching explicit stream succeeds
        match_resp = client.post(
            "/student/check_eligibility",
            json=self._base_route_payload(course="UG-BA", stream="Arts"),
        )
        self.assertEqual(match_resp.status_code, 200)

        # Generic course accepts valid explicit stream
        generic_ok = client.post(
            "/student/check_eligibility",
            json=self._base_route_payload(course="UG-Other-NonProf", stream="Science"),
        )
        self.assertEqual(generic_ok.status_code, 200)

    # ── 5. Previous-exam-specific percentages & route validation ─────────────

    def test_previous_exam_percentages_do_not_cross_bind(self):
        # Generic percentage must NOT satisfy Scheme 34 (SSC), Scheme 32 (HSC), or Scheme 4 (SSC)
        res_34_missing = evaluate_eligibility_statuses(
            _course_inputs("UG-BSc", percentage=95, ssc_percentage=None), [self.schemes[34]]
        )[0]
        self.assertEqual(res_34_missing["match_status"], MATCH_STATUS_NEEDS_STUDENT_INFO)
        self.assertIn("ssc_percentage", res_34_missing["missing_student_info"])

        res_32_missing = evaluate_eligibility_statuses(
            _course_inputs("UG-LLB", percentage=95, ssc_percentage=95, hsc_percentage=None),
            [self.schemes[32]],
        )[0]
        self.assertEqual(res_32_missing["match_status"], MATCH_STATUS_NEEDS_STUDENT_INFO)
        self.assertIn("hsc_percentage", res_32_missing["missing_student_info"])

        # Exact boundaries on Scheme 34 (SSC >= 60) and Scheme 32 (HSC >= 60)
        res_34_fail = evaluate_eligibility_statuses(
            _course_inputs("School-11-12", ssc_percentage=59.99), [self.schemes[34]]
        )[0]
        self.assertEqual(res_34_fail["failed_verified_rules"], ["min_previous_percentage"])
        res_34_pass = evaluate_eligibility_statuses(
            _course_inputs("School-11-12", ssc_percentage=60.0), [self.schemes[34]]
        )[0]
        self.assertEqual(res_34_pass["failed_verified_rules"], [])

        res_32_pass = evaluate_eligibility_statuses(
            _course_inputs("UG-LLB", hsc_percentage=60.0), [self.schemes[32]]
        )[0]
        self.assertEqual(res_32_pass["failed_verified_rules"], [])
        res_32_fail = evaluate_eligibility_statuses(
            _course_inputs("UG-LLB", hsc_percentage=59.99), [self.schemes[32]]
        )[0]
        self.assertEqual(res_32_fail["failed_verified_rules"], ["min_previous_percentage"])

    def test_route_academic_percentage_and_year_validation(self):
        client = self._client()
        pct_fields = (
            "ssc_percentage",
            "hsc_percentage",
            "hsc_math_percentage",
            "hsc_physics_percentage",
            "graduation_percentage",
        )
        for field in pct_fields:
            for bad in (-0.01, 100.01, "NaN", "Infinity", "abc", True):
                with self.subTest(field=field, bad=bad):
                    resp = client.post(
                        "/student/check_eligibility",
                        json=self._base_route_payload(**{field: bad}),
                    )
                    self.assertEqual(resp.status_code, 400)
            for valid in ("", None, 0, 100, "60.5"):
                with self.subTest(field=field, valid=valid):
                    resp = client.post(
                        "/student/check_eligibility",
                        json=self._base_route_payload(**{field: valid}),
                    )
                    self.assertEqual(resp.status_code, 200)

        # Year validation: blank -> None allowed; 1..5 allowed; 0 and 6 rejected
        for valid_year in (None, "", 1, 5):
            resp = client.post(
                "/student/check_eligibility",
                json=self._base_route_payload(year=valid_year),
            )
            self.assertEqual(resp.status_code, 200)
        for bad_year in (0, 6, -1, "abc", True):
            resp = client.post(
                "/student/check_eligibility",
                json=self._base_route_payload(year=bad_year),
            )
            self.assertEqual(resp.status_code, 400)

    # ── 6. Graduation stream & percentage rules (Scheme 31 Eklavya) ──────────

    def test_scheme_31_graduation_stream_thresholds_and_income_boundary(self):
        s31 = self.schemes[31]
        # Missing graduation_stream and graduation_percentage -> needs_student_information
        missing = evaluate_eligibility_statuses(
            _course_inputs("PG-MA", income=75000), [s31]
        )[0]
        self.assertEqual(missing["match_status"], MATCH_STATUS_NEEDS_STUDENT_INFO)
        self.assertIn("graduation_stream", missing["missing_student_info"])
        self.assertIn("graduation_percentage", missing["missing_student_info"])

        cases = [
            ("Arts", 59.99, True),
            ("Arts", 60.0, False),
            ("Commerce", 59.99, True),
            ("Commerce", 60.0, False),
            ("Law", 59.99, True),
            ("Law", 60.0, False),
            ("Science", 69.99, True),
            ("Science", 70.0, False),
            ("Education", 95.0, True),
        ]
        for grad_stream, grad_pct, should_fail in cases:
            with self.subTest(grad_stream=grad_stream, grad_pct=grad_pct):
                res = evaluate_eligibility_statuses(
                    _course_inputs(
                        "PG-MA" if grad_stream != "Science" else "PG-MSc",
                        income=75000,
                        graduation_stream=grad_stream,
                        graduation_percentage=grad_pct,
                    ),
                    [s31],
                )[0]
                self.assertEqual(
                    "min_percentage_by_stream" in res["failed_verified_rules"],
                    should_fail,
                )

        # Income boundary still strictly enforced (<= 75000)
        over_inc = evaluate_eligibility_statuses(
            _course_inputs("PG-MA", income=75001, graduation_stream="Arts", graduation_percentage=80),
            [s31],
        )[0]
        self.assertEqual(over_inc["match_status"], MATCH_STATUS_FAILS_VERIFIED)
        self.assertIn("income_criteria", over_inc["failed_verified_rules"])

    # ── 7. Active subject_min_percentages operator semantics ─────────────────

    def test_subject_min_percentages_strict_gt_and_missing_marks(self):
        scheme = _synthetic_scheme({
            "subject_min_percentages": [
                {"subject": "Mathematics", "min": 60, "op": "gt"},
                {"subject": "Physics", "min": 60, "op": "gt"},
            ]
        })
        # Missing marks -> needs_student_information (never coerced to 0 or pass)
        missing = evaluate_eligibility_statuses(
            {"hsc_math_percentage": 80, "hsc_physics_percentage": None}, [scheme]
        )[0]
        self.assertEqual(missing["match_status"], MATCH_STATUS_NEEDS_STUDENT_INFO)
        self.assertEqual(missing["missing_student_info"], ["hsc_physics_percentage"])

        # Exact 60 fails strict gt
        exact_60 = evaluate_eligibility_statuses(
            {"hsc_math_percentage": 60, "hsc_physics_percentage": 80}, [scheme]
        )[0]
        self.assertEqual(exact_60["match_status"], MATCH_STATUS_FAILS_VERIFIED)
        self.assertEqual(exact_60["failed_verified_rules"], ["subject_min_percentages"])

        # 60.01 in both passes
        pass_both = evaluate_eligibility_statuses(
            {"hsc_math_percentage": 60.01, "hsc_physics_percentage": 60.01}, [scheme]
        )[0]
        self.assertEqual(pass_both["match_status"], MATCH_STATUS_PASSES_VERIFIED)

    # ── 8. Unverified conditions (35, 36, 38, 44, 45) never auto-reject ──────

    def test_schemes_35_36_38_44_45_skip_unverified_rules(self):
        # Scheme 35: min_previous_percentage skipped
        r35 = evaluate_eligibility_statuses(
            _course_inputs("PG-MA", percentage=20, graduation_percentage=20), [self.schemes[35]]
        )[0]
        self.assertEqual(r35["match_status"], MATCH_STATUS_NEEDS_OFFICIAL_VERIFICATION)
        self.assertEqual(r35["failed_verified_rules"], [])
        self.assertIn("min_previous_percentage", r35["unverified_conditions"])

        # Scheme 36: percentage_rules skipped; PhD-NonProf matches PhD + Research
        r36 = evaluate_eligibility_statuses(
            _course_inputs("PhD-NonProf"), [self.schemes[36]]
        )[0]
        self.assertEqual(r36["match_status"], MATCH_STATUS_NEEDS_OFFICIAL_VERIFICATION)
        self.assertEqual(r36["failed_verified_rules"], [])
        self.assertIn("percentage_rules", r36["unverified_conditions"])

        # Scheme 38: course_levels and course_types skipped (no false rejection)
        for code in ("UG-BA", "PG-MA", "PhD-NonProf"):
            r38 = evaluate_eligibility_statuses(_course_inputs(code), [self.schemes[38]])[0]
            self.assertEqual(r38["match_status"], MATCH_STATUS_NEEDS_OFFICIAL_VERIFICATION)
            self.assertEqual(r38["failed_verified_rules"], [])
            self.assertIn("course_levels", r38["unverified_conditions"])
            self.assertIn("course_types", r38["unverified_conditions"])

        # Scheme 44: course_types and allowed_courses skipped; admission_exam_type matches NEET
        r44 = evaluate_eligibility_statuses(
            _course_inputs("UG-MBBS", religion="Muslim", admission_exam_type="NEET"),
            [self.schemes[44]],
        )[0]
        self.assertEqual(r44["match_status"], MATCH_STATUS_NEEDS_OFFICIAL_VERIFICATION)
        self.assertEqual(r44["failed_verified_rules"], [])
        self.assertIn("course_types", r44["unverified_conditions"])
        self.assertIn("allowed_courses", r44["unverified_conditions"])

        # Scheme 45: course_types and eligible_directorates remain skipped (no LLB->Agri misclass);
        # income_criteria <= 800000 is now active (Phase 3B.4)
        r45 = evaluate_eligibility_statuses(
            _course_inputs("UG-BSc-Agri", religion="Muslim", admission_type="CAP", income=800000),
            [self.schemes[45]],
        )[0]
        self.assertEqual(r45["match_status"], MATCH_STATUS_NEEDS_OFFICIAL_VERIFICATION)
        self.assertEqual(r45["failed_verified_rules"], [])
        self.assertIn("course_types", r45["unverified_conditions"])
        self.assertIn("eligible_directorates", r45["unverified_conditions"])
        self.assertNotIn("income_criteria", r45["unverified_conditions"])

        r45_high = evaluate_eligibility_statuses(
            _course_inputs("UG-BSc-Agri", religion="Muslim", admission_type="CAP", income=5000000),
            [self.schemes[45]],
        )[0]
        self.assertEqual(r45_high["match_status"], MATCH_STATUS_FAILS_VERIFIED)
        self.assertEqual(r45_high["failed_verified_rules"], ["income_criteria"])
        self.assertIn("course_types", r45_high["unverified_conditions"])

    def test_scheme_30_dependent_status_separate_from_applicant_type(self):
        s30 = self.schemes[30]
        # Missing is_dependent -> needs_student_information (never fails just because Day Scholar/Hosteller)
        for app_type in ("Day Scholar", "Hosteller"):
            with self.subTest(missing_app_type=app_type):
                res = evaluate_eligibility_statuses(
                    _course_inputs("UG-BE-BTech", applicant_type=app_type, is_dependent=None),
                    [s30],
                )[0]
                self.assertEqual(res["match_status"], MATCH_STATUS_NEEDS_STUDENT_INFO)
                self.assertEqual(res["failed_verified_rules"], [])
                self.assertIn("is_dependent", res["missing_student_info"])

        # Passing applicant_type="Dependent" must NOT bypass the separate is_dependent check
        res_legacy = evaluate_eligibility_statuses(
            _course_inputs("UG-BE-BTech", applicant_type="Dependent", is_dependent=None),
            [s30],
        )[0]
        self.assertEqual(res_legacy["match_status"], MATCH_STATUS_NEEDS_STUDENT_INFO)
        self.assertIn("is_dependent", res_legacy["missing_student_info"])

        # is_dependent=True passes applicant_types regardless of Day Scholar / Hosteller
        for app_type in ("Day Scholar", "Hosteller"):
            with self.subTest(dependent_true_app_type=app_type):
                res = evaluate_eligibility_statuses(
                    _course_inputs("UG-BE-BTech", applicant_type=app_type, is_dependent=True),
                    [s30],
                )[0]
                self.assertEqual(res["match_status"], MATCH_STATUS_NEEDS_OFFICIAL_VERIFICATION)
                self.assertEqual(res["failed_verified_rules"], [])

        # is_dependent=False fails applicant_types
        res_false = evaluate_eligibility_statuses(
            _course_inputs("UG-BE-BTech", applicant_type="Day Scholar", is_dependent=False),
            [s30],
        )[0]
        self.assertEqual(res_false["match_status"], MATCH_STATUS_FAILS_VERIFIED)
        self.assertEqual(res_false["failed_verified_rules"], ["applicant_types"])

        # Other Hosteller-only schemes remain unchanged even when is_dependent=True
        res_s26 = evaluate_eligibility_statuses(
            _course_inputs("UG-MBBS", applicant_type="Day Scholar", is_dependent=True),
            [self.schemes[26]],
        )[0]
        self.assertEqual(res_s26["match_status"], MATCH_STATUS_FAILS_VERIFIED)
        self.assertIn("applicant_types", res_s26["failed_verified_rules"])

        # Route validation & end-to-end evaluation
        client = self._client()
        for valid_dep, expected_fail, expected_miss in (
            (None, False, True),
            ("", False, True),
            ("yes", False, False),
            (True, False, False),
            ("no", True, False),
            (False, True, False),
        ):
            with self.subTest(route_is_dependent=valid_dep):
                resp = client.post(
                    "/student/check_eligibility",
                    json=self._base_route_payload(course="UG-BE-BTech", is_dependent=valid_dep),
                )
                self.assertEqual(resp.status_code, 200)
                r30 = {r["scheme_id"]: r for r in resp.get_json()["match_results"]}[30]
                self.assertEqual("applicant_types" in r30["failed_verified_rules"], expected_fail)
                self.assertEqual("is_dependent" in r30["missing_student_info"], expected_miss)

        for bad_dep in ("maybe", 1, 0, []):
            resp = client.post(
                "/student/check_eligibility",
                json=self._base_route_payload(course="UG-BE-BTech", is_dependent=bad_dep),
            )
            self.assertEqual(resp.status_code, 400)

    def test_scheme_44_admission_exam_type_separate_from_admission_type(self):
        s44 = self.schemes[44]
        # Missing admission_exam_type -> needs_student_information even with Regular or CAP
        for adm_type in ("Regular", "CAP"):
            with self.subTest(missing_adm_type=adm_type):
                res = evaluate_eligibility_statuses(
                    _course_inputs(
                        "UG-MBBS",
                        religion="Muslim",
                        admission_type=adm_type,
                        admission_exam_type=None,
                    ),
                    [s44],
                )[0]
                self.assertEqual(res["match_status"], MATCH_STATUS_NEEDS_STUDENT_INFO)
                self.assertEqual(res["failed_verified_rules"], [])
                self.assertIn("admission_exam_type", res["missing_student_info"])

        # CET, NEET, Merit all pass admission_types (Scheme 44 stays needs_official_verification)
        for exam in ("CET", "NEET", "Merit"):
            with self.subTest(matching_exam=exam):
                res = evaluate_eligibility_statuses(
                    _course_inputs(
                        "UG-MBBS",
                        religion="Muslim",
                        admission_type="Regular",
                        admission_exam_type=exam,
                    ),
                    [s44],
                )[0]
                self.assertEqual(res["match_status"], MATCH_STATUS_NEEDS_OFFICIAL_VERIFICATION)
                self.assertEqual(res["failed_verified_rules"], [])

        # Non-matching values (including "Other", "Regular", "CAP") fail admission_types
        for non_match in ("Other", "Regular", "CAP"):
            with self.subTest(non_matching_exam=non_match):
                res = evaluate_eligibility_statuses(
                    _course_inputs(
                        "UG-MBBS",
                        religion="Muslim",
                        admission_type="CAP",
                        admission_exam_type=non_match,
                    ),
                    [s44],
                )[0]
                self.assertEqual(res["match_status"], MATCH_STATUS_FAILS_VERIFIED)
                self.assertEqual(res["failed_verified_rules"], ["admission_types"])

        # Other schemes using Regular/CAP remain unaffected by admission_exam_type="NEET"
        res_s40 = evaluate_eligibility_statuses(
            _course_inputs(
                "UG-BE-BTech",
                applicant_type="Hosteller",
                admission_type="Regular",
                admission_exam_type="NEET",
            ),
            [self.schemes[40]],
        )[0]
        self.assertEqual(res_s40["match_status"], MATCH_STATUS_FAILS_VERIFIED)
        self.assertIn("admission_types", res_s40["failed_verified_rules"])

        # Route validation & end-to-end evaluation
        client = self._client()
        for valid_exam, expected_fail, expected_miss in (
            (None, False, True),
            ("", False, True),
            ("CET", False, False),
            ("NEET", False, False),
            ("Merit", False, False),
            ("Other", True, False),
        ):
            with self.subTest(route_exam=valid_exam):
                resp = client.post(
                    "/student/check_eligibility",
                    json=self._base_route_payload(
                        course="UG-MBBS",
                        religion="Muslim",
                        admission_type="Regular",
                        admission_exam_type=valid_exam,
                    ),
                )
                self.assertEqual(resp.status_code, 200)
                r44 = {r["scheme_id"]: r for r in resp.get_json()["match_results"]}[44]
                self.assertEqual("admission_types" in r44["failed_verified_rules"], expected_fail)
                self.assertEqual("admission_exam_type" in r44["missing_student_info"], expected_miss)

        for bad_exam in ("Regular", "CAP", "JEE", True, 123):
            resp = client.post(
                "/student/check_eligibility",
                json=self._base_route_payload(
                    course="UG-MBBS",
                    religion="Muslim",
                    admission_exam_type=bad_exam,
                ),
            )
            self.assertEqual(resp.status_code, 400)

    def test_combined_process_and_entrance_admission_requirements_checked_independently(self):
        mixed_scheme = _synthetic_scheme({"admission_types": ["CAP", "NEET"]})
        cases = [
            ("CAP", "NEET", MATCH_STATUS_PASSES_VERIFIED, [], []),
            ("CAP", None, MATCH_STATUS_NEEDS_STUDENT_INFO, [], ["admission_exam_type"]),
            (None, "NEET", MATCH_STATUS_NEEDS_STUDENT_INFO, [], ["admission_type"]),
            (None, None, MATCH_STATUS_NEEDS_STUDENT_INFO, [], ["admission_type", "admission_exam_type"]),
            ("CAP", "CET", MATCH_STATUS_FAILS_VERIFIED, ["admission_types"], []),
            ("Regular", "NEET", MATCH_STATUS_FAILS_VERIFIED, ["admission_types"], []),
            ("Regular", None, MATCH_STATUS_FAILS_VERIFIED, ["admission_types"], ["admission_exam_type"]),
            ("Regular", "CET", MATCH_STATUS_FAILS_VERIFIED, ["admission_types"], []),
        ]
        for adm, exam, expected_status, expected_fail, expected_miss in cases:
            with self.subTest(admission_type=adm, admission_exam_type=exam):
                res = evaluate_eligibility_statuses(
                    {"admission_type": adm, "admission_exam_type": exam},
                    [mixed_scheme],
                )[0]
                self.assertEqual(res["match_status"], expected_status)
                self.assertEqual(res["failed_verified_rules"], expected_fail)
                self.assertEqual(res["missing_student_info"], expected_miss)

        # CAP still matches Regular when no entrance requirement exists
        regular_only = _synthetic_scheme({"admission_types": ["Regular"]})
        res_cap = evaluate_eligibility_statuses(
            {"admission_type": "CAP", "admission_exam_type": "Other"},
            [regular_only],
        )[0]
        self.assertEqual(res_cap["match_status"], MATCH_STATUS_PASSES_VERIFIED)

    # ── 9. Scheme 28 applicant_types correction ──────────────────────────────

    def test_scheme_28_applicant_types_student_and_gender_female(self):
        s28 = self.schemes[28]
        self.assertEqual(s28["eligibility"]["applicant_types"], ["Student"])
        self.assertEqual(s28["eligibility"]["gender"], ["Female"])

        female_res = evaluate_eligibility_statuses(
            _course_inputs("UG-MBBS", gender="Female", applicant_type="Day Scholar"), [s28]
        )[0]
        self.assertEqual(female_res["match_status"], MATCH_STATUS_NEEDS_OFFICIAL_VERIFICATION)
        self.assertEqual(female_res["failed_verified_rules"], [])

        male_res = evaluate_eligibility_statuses(
            _course_inputs("UG-MBBS", gender="Male", applicant_type="Day Scholar"), [s28]
        )[0]
        self.assertEqual(male_res["match_status"], MATCH_STATUS_FAILS_VERIFIED)
        self.assertEqual(male_res["failed_verified_rules"], ["gender"])

    # ── 10. Scheme 33 evidence handling ──────────────────────────────────────

    def test_scheme_33_evidence_flags_and_active_rules(self):
        s33 = self.schemes[33]
        self.assertEqual(
            s33.get("rule_evidence", {}).get("subject_min_percentages"),
            "needs_official_verification",
        )
        self.assertEqual(
            s33.get("rule_evidence", {}).get("hsc_stream"),
            "needs_official_verification",
        )

        # Low/boundary Maths & Physics marks must NOT cause automatic rejection
        r_subj = evaluate_eligibility_statuses(
            _course_inputs(
                "UG-BSc",
                hsc_percentage=65,
                hsc_stream="Science",
                hsc_math_percentage=60,
                hsc_physics_percentage=55,
            ),
            [s33],
        )[0]
        self.assertEqual(r_subj["match_status"], MATCH_STATUS_NEEDS_OFFICIAL_VERIFICATION)
        self.assertEqual(r_subj["failed_verified_rules"], [])
        self.assertIn("subject_min_percentages", r_subj["unverified_conditions"])
        self.assertIn("hsc_stream", r_subj["unverified_conditions"])

        # Overall HSC percentage remains active at >= 60
        r_59 = evaluate_eligibility_statuses(
            _course_inputs("UG-BSc", hsc_percentage=59.99), [s33]
        )[0]
        self.assertEqual(r_59["match_status"], MATCH_STATUS_FAILS_VERIFIED)
        self.assertEqual(r_59["failed_verified_rules"], ["min_previous_percentage"])

        r_60 = evaluate_eligibility_statuses(
            _course_inputs("UG-BSc", hsc_percentage=60.0), [s33]
        )[0]
        self.assertEqual(r_60["failed_verified_rules"], [])

        # Non-Science course still fails active course_types and eligible_streams
        r_ba = evaluate_eligibility_statuses(
            _course_inputs("UG-BA", hsc_percentage=90), [s33]
        )[0]
        self.assertEqual(r_ba["match_status"], MATCH_STATUS_FAILS_VERIFIED)
        self.assertIn("course_types", r_ba["failed_verified_rules"])
        self.assertIn("eligible_streams", r_ba["failed_verified_rules"])

    def test_scheme_33_ug_other_nonprof_stream_handling_via_route(self):
        client = self._client()

        # 1. UG-Other-NonProf + Science -> emits Science in course_types; unverified subject/hsc_stream stay skipped
        sci_resp = client.post(
            "/student/check_eligibility",
            json=self._base_route_payload(
                course="UG-Other-NonProf",
                stream="Science",
                hsc_percentage=65,
                hsc_stream="Science",
                hsc_math_percentage=60,
                hsc_physics_percentage=55,
            ),
        )
        self.assertEqual(sci_resp.status_code, 200)
        sci_by_id = {r["scheme_id"]: r for r in sci_resp.get_json()["match_results"]}
        r33_sci = sci_by_id[33]
        self.assertEqual(r33_sci["match_status"], MATCH_STATUS_NEEDS_OFFICIAL_VERIFICATION)
        self.assertEqual(r33_sci["failed_verified_rules"], [])
        self.assertIn("subject_min_percentages", r33_sci["unverified_conditions"])
        self.assertIn("hsc_stream", r33_sci["unverified_conditions"])

        # Overall HSC percentage cutoff remains active for UG-Other-NonProf + Science
        sci_low_resp = client.post(
            "/student/check_eligibility",
            json=self._base_route_payload(
                course="UG-Other-NonProf",
                stream="Science",
                hsc_percentage=59.99,
            ),
        )
        self.assertEqual(sci_low_resp.status_code, 200)
        r33_low = {r["scheme_id"]: r for r in sci_low_resp.get_json()["match_results"]}[33]
        self.assertEqual(r33_low["match_status"], MATCH_STATUS_FAILS_VERIFIED)
        self.assertEqual(r33_low["failed_verified_rules"], ["min_previous_percentage"])

        # Unrelated scholarships preserve Non-Professional / non-Technical classifications
        self.assertNotIn("course_types", sci_by_id[41]["failed_verified_rules"])
        self.assertIn("course_types", sci_by_id[40]["failed_verified_rules"])

        # 2. UG-Other-NonProf + Arts -> must NOT emit Science; fails Scheme 33 course_types & eligible_streams
        arts_resp = client.post(
            "/student/check_eligibility",
            json=self._base_route_payload(
                course="UG-Other-NonProf",
                stream="Arts",
                hsc_percentage=85,
            ),
        )
        self.assertEqual(arts_resp.status_code, 200)
        r33_arts = {r["scheme_id"]: r for r in arts_resp.get_json()["match_results"]}[33]
        self.assertEqual(r33_arts["match_status"], MATCH_STATUS_FAILS_VERIFIED)
        self.assertIn("course_types", r33_arts["failed_verified_rules"])
        self.assertIn("eligible_streams", r33_arts["failed_verified_rules"])

        # 3. UG-Other-NonProf + missing stream -> needs_student_information: ["stream"], not false rejection
        miss_resp = client.post(
            "/student/check_eligibility",
            json=self._base_route_payload(
                course="UG-Other-NonProf",
                stream="",
                hsc_percentage=85,
            ),
        )
        self.assertEqual(miss_resp.status_code, 200)
        r33_miss = {r["scheme_id"]: r for r in miss_resp.get_json()["match_results"]}[33]
        self.assertEqual(r33_miss["match_status"], MATCH_STATUS_NEEDS_STUDENT_INFO)
        self.assertEqual(r33_miss["failed_verified_rules"], [])
        self.assertIn("stream", r33_miss["missing_student_info"])

        # 4. Existing UG-BSc + Science behavior preserved (and conflicting stream still 400)
        bsc_resp = client.post(
            "/student/check_eligibility",
            json=self._base_route_payload(
                course="UG-BSc",
                hsc_percentage=65,
                hsc_math_percentage=60,
                hsc_physics_percentage=55,
            ),
        )
        self.assertEqual(bsc_resp.status_code, 200)
        r33_bsc = {r["scheme_id"]: r for r in bsc_resp.get_json()["match_results"]}[33]
        self.assertEqual(r33_bsc["match_status"], MATCH_STATUS_NEEDS_OFFICIAL_VERIFICATION)
        self.assertEqual(r33_bsc["failed_verified_rules"], [])

        bsc_conflict = client.post(
            "/student/check_eligibility",
            json=self._base_route_payload(course="UG-BSc", stream="Arts"),
        )
        self.assertEqual(bsc_conflict.status_code, 400)

        # Static COURSE_MAP entry for UG-Other-NonProf stays non-Science
        self.assertEqual(COURSE_MAP["UG-Other-NonProf"], ("UG", ("Non-Professional",), (), None))

    # ── 11. Phase 0 status precedence & Phase 1 income integration ───────────

    def test_status_precedence_and_route_summary_integrity(self):
        # fails > missing > unverified > passes
        scheme = _synthetic_scheme(
            {
                "domicile": "Maharashtra",
                "previous_exam": "HSC",
                "min_previous_percentage": 60,
            },
            unverified_conditions=["special_condition"],
        )
        self.assertEqual(
            evaluate_eligibility_statuses(
                {"domicile": "Outside Maharashtra", "hsc_percentage": None}, [scheme]
            )[0]["match_status"],
            MATCH_STATUS_FAILS_VERIFIED,
        )
        self.assertEqual(
            evaluate_eligibility_statuses(
                {"domicile": "Maharashtra", "hsc_percentage": None}, [scheme]
            )[0]["match_status"],
            MATCH_STATUS_NEEDS_STUDENT_INFO,
        )
        self.assertEqual(
            evaluate_eligibility_statuses(
                {"domicile": "Maharashtra", "hsc_percentage": 60}, [scheme]
            )[0]["match_status"],
            MATCH_STATUS_NEEDS_OFFICIAL_VERIFICATION,
        )

        # Full POST route preserves exact income + academic fields and summarizes all 45 schemes
        client = self._client()
        resp = client.post(
            "/student/check_eligibility",
            json=self._base_route_payload(
                course="PG-MSc",
                income=MAX_ANNUAL_INCOME,
                graduation_stream="Science",
                graduation_percentage=70,
            ),
        )
        self.assertEqual(resp.status_code, 200)
        body = resp.get_json()
        self.assertEqual(len(body["match_results"]), 45)
        self.assertEqual(sum(body["match_status_summary"].values()), 45)
        self.assertEqual(set(body["match_status_summary"].keys()), set(MATCH_STATUS_LABELS.keys()))
        by_id = {r["scheme_id"]: r for r in body["match_results"]}
        self.assertIn("income_criteria", by_id[31]["failed_verified_rules"])
        self.assertNotIn("min_percentage_by_stream", by_id[31]["failed_verified_rules"])

    # ── 12. Frontend conditional visibility & payload contract ───────────────

    @unittest.skipUnless(shutil.which("node"), "node is required to execute JS contract test")
    def test_frontend_academic_visibility_sanitization_and_validation(self):
        script = r"""
const assert = require('assert');
const fs = require('fs');
const vm = require('vm');

const src = fs.readFileSync(process.argv[1], 'utf8');
let lastPayload = null;
let lastToast = null;
const values = {};
const elements = {};
function getEl(id) {
  if (!elements[id]) {
    elements[id] = {
      id,
      get value() { return values[id] ?? ''; },
      set value(v) { values[id] = v; },
      style: {},
      classList: { add() {}, remove() {} },
      focus() {},
      innerHTML: '',
      offsetHeight: 0,
      addEventListener() {},
    };
  }
  return elements[id];
}

const sandbox = {
  document: {
    querySelector: () => null,
    querySelectorAll: () => [],
    getElementById: getEl,
    addEventListener() {},
  },
  window: { scrollTo() {} },
  setTimeout: () => {},
  showToast: (msg) => { lastToast = msg; },
  fetch: async (url, opts) => {
    lastPayload = JSON.parse(opts.body);
    return { ok: true, json: async () => ({ success: true, eligible_schemes: [] }) };
  },
  console,
};
vm.runInNewContext(src, sandbox, { filename: 'student-eligibility.js' });
const plain = (obj) => JSON.parse(JSON.stringify(obj));

// Conditional visibility matrix
assert.deepStrictEqual(plain(sandbox.getAcademicFieldVisibility('School-11-12', '')), {
  currentClass: true, year: false, stream: false,
  sscPct: true, hscPct: false,
  hscStream: false, hscMath: false, hscPhysics: false,
  gradStream: false, gradPct: false,
});
assert.deepStrictEqual(plain(sandbox.getAcademicFieldVisibility('UG-BSc', '')), {
  currentClass: false, year: true, stream: false,
  sscPct: true, hscPct: true,
  hscStream: true, hscMath: true, hscPhysics: true,
  gradStream: false, gradPct: false,
});
assert.deepStrictEqual(plain(sandbox.getAcademicFieldVisibility('UG-LLB', '')), {
  currentClass: false, year: true, stream: false,
  sscPct: true, hscPct: true,
  hscStream: false, hscMath: false, hscPhysics: false,
  gradStream: false, gradPct: false,
});
assert.deepStrictEqual(plain(sandbox.getAcademicFieldVisibility('UG-Other-NonProf', 'Science')), {
  currentClass: false, year: true, stream: true,
  sscPct: true, hscPct: true,
  hscStream: true, hscMath: true, hscPhysics: true,
  gradStream: false, gradPct: false,
});
assert.deepStrictEqual(plain(sandbox.getAcademicFieldVisibility('PG-MA', '')), {
  currentClass: false, year: true, stream: false,
  sscPct: false, hscPct: false,
  hscStream: false, hscMath: false, hscPhysics: false,
  gradStream: true, gradPct: true,
});
assert.deepStrictEqual(plain(sandbox.getAcademicFieldVisibility('PG-ME-MTech', '')), {
  currentClass: false, year: true, stream: true,
  sscPct: false, hscPct: false,
  hscStream: false, hscMath: false, hscPhysics: false,
  gradStream: false, gradPct: false,
});
assert.deepStrictEqual(plain(sandbox.getAcademicFieldVisibility('ITI', '')), {
  currentClass: false, year: true, stream: false,
  sscPct: false, hscPct: false,
  hscStream: false, hscMath: false, hscPhysics: false,
  gradStream: false, gradPct: false,
});
assert.deepStrictEqual(plain(sandbox.getAcademicFieldVisibility('PhD-NonProf', '')), {
  currentClass: false, year: true, stream: false,
  sscPct: false, hscPct: false,
  hscStream: false, hscMath: false, hscPhysics: false,
  gradStream: false, gradPct: false,
});

// Special eligibility field visibility (Scheme 30 dependent & Scheme 44 entrance exam)
assert.deepStrictEqual(plain(sandbox.getSpecialEligibilityFieldVisibility('School-11-12')), {
  isDependent: false, admissionExamType: false,
});
assert.deepStrictEqual(plain(sandbox.getSpecialEligibilityFieldVisibility('UG-MBBS')), {
  isDependent: true, admissionExamType: true,
});
assert.deepStrictEqual(plain(sandbox.getSpecialEligibilityFieldVisibility('PG-MD-MS')), {
  isDependent: true, admissionExamType: true,
});
assert.deepStrictEqual(plain(sandbox.getAcademicFieldVisibility('PG-MSc-Nursing', '')), {
  currentClass: false, year: true, stream: true,
  sscPct: false, hscPct: false,
  hscStream: false, hscMath: false, hscPhysics: false,
  gradStream: true, gradPct: true,
});
assert.deepStrictEqual(plain(sandbox.getSpecialEligibilityFieldVisibility('PG-MSc-Nursing')), {
  isDependent: true, admissionExamType: true,
});
assert.deepStrictEqual(plain(sandbox.getSpecialEligibilityFieldVisibility('Diploma-Engg')), {
  isDependent: true, admissionExamType: false,
});
assert.deepStrictEqual(plain(sandbox.getSpecialEligibilityFieldVisibility('ITI')), {
  isDependent: false, admissionExamType: false,
});
assert.deepStrictEqual(plain(sandbox.getSpecialEligibilityFieldVisibility('PhD-NonProf')), {
  isDependent: false, admissionExamType: false,
});

(async () => {
  // School-11-12 sends year=null and nulls hidden UG/PG fields even if stale values remain
  Object.assign(values, {
    'elig-domicile': 'mh', 'elig-caste': 'SC', 'elig-religion': 'Buddhist',
    'elig-gender': 'Female', 'elig-income': '50000', 'elig-ssc-status': 'Pass',
    'elig-employment': 'Unemployed', 'elig-course': 'School-11-12',
    'elig-admission': 'Regular', 'elig-year': '3', 'elig-class': '11th',
    'elig-stream': 'Science', 'elig-ssc-percent': '82.5', 'elig-hsc-percent': '70',
    'elig-hsc-stream': 'Science', 'elig-hsc-math': '90', 'elig-hsc-physics': '88',
    'elig-grad-stream': 'Arts', 'elig-grad-percent': '65', 'elig-percent': '82.5',
    'elig-gap': 'none', 'elig-applicant': 'DayScholar',
    'elig-disability': 'no', 'elig-disability-percent': '',
  });
  await sandbox.runEligibilityCheck({ preventDefault() {} });
  assert.strictEqual(lastPayload.course, 'School-11-12');
  assert.strictEqual(lastPayload.year, null);
  assert.strictEqual(lastPayload.current_class, '11th');
  assert.strictEqual(lastPayload.ssc_percentage, 82.5);
  assert.strictEqual(lastPayload.stream, null);
  assert.strictEqual(lastPayload.hsc_percentage, null);
  assert.strictEqual(lastPayload.hsc_stream, null);
  assert.strictEqual(lastPayload.hsc_math_percentage, null);
  assert.strictEqual(lastPayload.hsc_physics_percentage, null);
  assert.strictEqual(lastPayload.graduation_stream, null);
  assert.strictEqual(lastPayload.graduation_percentage, null);
  assert.strictEqual(lastPayload.is_dependent, null);
  assert.strictEqual(lastPayload.admission_exam_type, null);

  // UG-MBBS sends separate is_dependent boolean and admission_exam_type without altering Day Scholar / Regular
  Object.assign(values, {
    'elig-course': 'UG-MBBS',
    'elig-year': '1',
    'elig-ssc-percent': '',
    'elig-admission': 'Regular',
    'elig-admission-exam': 'NEET',
    'elig-applicant': 'DayScholar',
    'elig-dependent': 'yes',
  });
  lastPayload = null;
  await sandbox.runEligibilityCheck({ preventDefault() {} });
  assert.strictEqual(lastPayload.applicant_type, 'Day Scholar');
  assert.strictEqual(lastPayload.is_dependent, true);
  assert.strictEqual(lastPayload.admission_type, 'Regular');
  assert.strictEqual(lastPayload.admission_exam_type, 'NEET');

  values['elig-dependent'] = 'no';
  values['elig-admission-exam'] = '';
  lastPayload = null;
  await sandbox.runEligibilityCheck({ preventDefault() {} });
  assert.strictEqual(lastPayload.is_dependent, false);
  assert.strictEqual(lastPayload.admission_exam_type, null);

  // Invalid visible optional percentage is rejected with toast
  values['elig-course'] = 'School-11-12';
  values['elig-ssc-percent'] = '105';
  lastPayload = null;
  lastToast = null;
  await sandbox.runEligibilityCheck({ preventDefault() {} });
  assert.strictEqual(lastPayload, null);
  assert(lastToast && lastToast.includes('SSC percentage'));
})().catch(err => { console.error(err); process.exit(1); });
"""
        proc = subprocess.run(
            ["node", "-e", script, str(JS_PATH)],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(
            proc.returncode,
            0,
            f"JS visibility/payload test failed:\nSTDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}",
        )


if __name__ == "__main__":
    unittest.main()
