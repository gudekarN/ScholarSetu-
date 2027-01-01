"""Focused tests for Phase 2 Step 2B inactive directorate metadata preparation."""
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.environ.setdefault("SECRET_KEY", "test-only-secret")
os.environ.setdefault("SUPERADMIN_PASSWORD_HASH", "test-only-hash")

from app.routes.student import COURSE_DIRECTORATE_MAP, COURSE_MAP
from app.utils import (
    _ACTIVE_RULE_KEYS,
    MATCH_STATUS_NEEDS_OFFICIAL_VERIFICATION,
    MATCH_STATUS_NEEDS_STUDENT_INFO,
    evaluate_eligibility_statuses,
)

DATA_PATH = ROOT / "app" / "static" / "data" / "scholarships.json"
HTML_PATH = ROOT / "app" / "templates" / "student_dashboard.html"

VALID_EVIDENCE_STATUSES = {
    "confirmed",
    "multi_ambiguous",
    "partial_portal_only",
    "unverified",
    "generic_ambiguous",
}

EXPECTED_SCHEME_DIRECTORATES = {
    23: ["DTE"],
    24: ["DTE", "DOA"],
    31: ["DHE"],
    41: ["DHE"],
    43: ["DTE"],
    44: ["DMER"],
    45: ["MCAER"],
}


EXPECTED_ACTIVE_DIRECTORATE_SCHEMES = {23, 31, 41, 43}
EXPECTED_INACTIVE_DIRECTORATE_SCHEMES = {24, 44, 45}


class EligibilityPhase2DirectorateMetadataTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.schemes = json.loads(DATA_PATH.read_text(encoding="utf-8"))
        cls.by_id = {s["scheme_id"]: s for s in cls.schemes}
        cls.head_schemes = json.loads(
            subprocess.check_output(
                ["git", "show", "5f4e5aa:app/static/data/scholarships.json"],
                cwd=str(ROOT),
            ).decode("utf-8")
        )
        cls.baseline_5c42946 = json.loads(
            subprocess.check_output(
                ["git", "show", "5c42946:app/static/data/scholarships.json"],
                cwd=str(ROOT),
            ).decode("utf-8")
        )

    def test_all_48_course_codes_have_structured_directorate_metadata(self):
        html = HTML_PATH.read_text(encoding="utf-8")
        match = re.search(r'id="elig-course".*?</select>', html, re.S)
        html_codes = [
            c for c in re.findall(r'<option[^>]*value="([^"]*)"', match.group(0)) if c
        ]
        self.assertEqual(len(html_codes), 48)
        self.assertEqual(len(COURSE_DIRECTORATE_MAP), 48)
        self.assertEqual(set(COURSE_DIRECTORATE_MAP.keys()), set(COURSE_MAP.keys()))
        self.assertEqual(set(COURSE_DIRECTORATE_MAP.keys()), set(html_codes))

        required_keys = {
            "directorates",
            "evidence_status",
            "needs_institution_info",
            "needs_exact_course",
            "additional_info_needed",
            "note",
        }
        for code, meta in COURSE_DIRECTORATE_MAP.items():
            with self.subTest(course_code=code):
                self.assertEqual(set(meta.keys()), required_keys)
                self.assertIsInstance(meta["directorates"], tuple)
                self.assertIn(meta["evidence_status"], VALID_EVIDENCE_STATUSES)
                self.assertIsInstance(meta["needs_institution_info"], bool)
                self.assertIsInstance(meta["needs_exact_course"], bool)
                self.assertIsInstance(meta["additional_info_needed"], tuple)
                self.assertTrue(meta["note"].strip())

    def test_ambiguity_and_unknown_authority_distinctions(self):
        # Multiple possible directorates stay marked multi_ambiguous with additional info required
        for code in ("School-11-12", "UG-BFA", "UG-BEd", "UG-BAMS", "UG-BHMS", "UG-BUMS"):
            with self.subTest(multi_code=code):
                meta = COURSE_DIRECTORATE_MAP[code]
                self.assertEqual(meta["evidence_status"], "multi_ambiguous")
                self.assertGreater(len(meta["directorates"]), 1)
                self.assertTrue(meta["needs_institution_info"])
                self.assertTrue(meta["additional_info_needed"])

        # Known courses with unverified authority MUST NOT claim needs_exact_course=True
        for code in ("UG-BCA", "UG-BBA", "PG-ME-MTech", "ITI"):
            with self.subTest(unverified_code=code):
                meta = COURSE_DIRECTORATE_MAP[code]
                self.assertEqual(meta["evidence_status"], "unverified")
                self.assertEqual(meta["directorates"], ())
                self.assertFalse(meta["needs_exact_course"])

        # Generic/combined catch-alls MUST require exact course identification
        for code in (
            "UG-Other-Prof",
            "UG-Other-NonProf",
            "PG-Other-Prof",
            "PG-Other-NonProf",
            "Diploma-Other",
            "PhD-Tech",
            "PhD-Prof",
            "PhD-NonProf",
        ):
            with self.subTest(generic_code=code):
                meta = COURSE_DIRECTORATE_MAP[code]
                self.assertEqual(meta["evidence_status"], "generic_ambiguous")
                self.assertEqual(meta["directorates"], ())
                self.assertTrue(meta["needs_exact_course"])

    def test_existing_course_map_structure_unchanged(self):
        for code, entry in COURSE_MAP.items():
            with self.subTest(course_code=code):
                self.assertIsInstance(entry, tuple)
                self.assertEqual(len(entry), 4)
        self.assertEqual(COURSE_MAP["UG-BFA"], ("UG", ("Non-Professional",), ("BFA",), None))
        self.assertEqual(COURSE_MAP["UG-BE-BTech"], ("UG", ("Technical",), ("BE/BTech",), None))
        self.assertEqual(COURSE_MAP["UG-MBBS"], ("UG", ("Professional", "Medical"), ("MBBS",), None))
        self.assertEqual(COURSE_MAP["UG-BSc-Agri"], ("UG", ("Professional", "Agriculture"), ("BSc Agri",), None))

    def test_only_seven_target_schemes_have_eligible_directorates_with_expected_activation(self):
        self.assertIn("eligible_directorates", _ACTIVE_RULE_KEYS)

        found_ids = []
        for s in self.schemes:
            sid = s["scheme_id"]
            if "eligible_directorates" in s["eligibility"]:
                found_ids.append(sid)
                self.assertEqual(s["eligibility"]["eligible_directorates"], EXPECTED_SCHEME_DIRECTORATES[sid])
                ev = s.get("rule_evidence", {}).get("eligible_directorates")
                if sid in EXPECTED_ACTIVE_DIRECTORATE_SCHEMES:
                    self.assertIsNone(ev)
                else:
                    self.assertIn(sid, EXPECTED_INACTIVE_DIRECTORATE_SCHEMES)
                    self.assertEqual(ev, "needs_official_verification")
        self.assertEqual(sorted(found_ids), sorted(EXPECTED_SCHEME_DIRECTORATES.keys()))

        # Cross-directorate schemes and held Scheme 40 must NOT carry eligible_directorates
        for sid in (1, 2, 12, 16, 21, 30, 37, 39, 40):
            self.assertNotIn("eligible_directorates", self.by_id[sid]["eligibility"])

    def test_no_unintended_eligibility_outcome_changes_outside_activated_schemes(self):
        # Verify exact parity of match_status, failed_verified_rules, missing_student_info
        # against immutable pre-Step-2B baseline commit 5f4e5aa for all 41 non-activated schemes.
        profiles = []
        for code in ("UG-BE-BTech", "UG-MBBS", "UG-BSc-Agri", "UG-BFA", "PG-MSc-Nursing", "UG-Other-Prof"):
            level, types, canon, derived = COURSE_MAP[code]
            dir_meta = COURSE_DIRECTORATE_MAP[code]
            profiles.append({
                "domicile": "Maharashtra",
                "caste": "Open",
                "religion": "Muslim",
                "gender": "Female",
                "income": 70000,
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
            })

        for inp in profiles:
            old_res = evaluate_eligibility_statuses(inp, self.head_schemes)
            base_2b_res = evaluate_eligibility_statuses(inp, self.baseline_5c42946)
            new_res = evaluate_eligibility_statuses(inp, self.schemes)
            self.assertEqual(len(old_res), 45)
            self.assertEqual(len(base_2b_res), 45)
            self.assertEqual(len(new_res), 45)
            for o, b, n in zip(old_res, base_2b_res, new_res):
                sid = o["scheme_id"]
                with self.subTest(course=inp["course_code"], scheme_id=sid):
                    if sid in EXPECTED_INACTIVE_DIRECTORATE_SCHEMES:
                        self.assertIn("eligible_directorates", n["unverified_conditions"])
                    if sid in EXPECTED_ACTIVE_DIRECTORATE_SCHEMES:
                        continue
                    if sid == 37:
                        # Phase 4C.1: baseline/head S37 was unverified-only; current adds only
                        # the verified Freedom Fighter relation missing-input requirement.
                        for baseline_result in (o, b):
                            self.assertEqual(
                                baseline_result["match_status"],
                                MATCH_STATUS_NEEDS_OFFICIAL_VERIFICATION,
                            )
                            self.assertEqual(
                                baseline_result["failed_verified_rules"], []
                            )
                            self.assertEqual(
                                baseline_result["missing_student_info"], []
                            )
                            self.assertEqual(
                                baseline_result["unverified_conditions"],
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
                    self.assertEqual(n["match_status"], o["match_status"])
                    self.assertEqual(n["failed_verified_rules"], o["failed_verified_rules"])
                    self.assertEqual(n["missing_student_info"], o["missing_student_info"])
                    self.assertEqual(n["match_status"], b["match_status"])
                    self.assertEqual(n["failed_verified_rules"], b["failed_verified_rules"])
                    self.assertEqual(n["missing_student_info"], b["missing_student_info"])
                    expected_unverified = (
                        [c for c in b["unverified_conditions"] if c != "income_criteria"]
                        if sid == 45
                        else b["unverified_conditions"]
                    )
                    self.assertEqual(n["unverified_conditions"], expected_unverified)


if __name__ == "__main__":
    unittest.main()
