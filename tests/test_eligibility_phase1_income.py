"""Focused tests for Phase 1 exact income handling, boundaries, and slabs."""
import json
import os
from pathlib import Path
import shutil
import subprocess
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
    MATCH_STATUS_NEEDS_OFFICIAL_VERIFICATION,
    MATCH_STATUS_NEEDS_STUDENT_INFO,
    MATCH_STATUS_PASSES_VERIFIED,
    MAX_ANNUAL_INCOME,
    evaluate_eligibility_statuses,
)

DATA_PATH = ROOT / "app" / "static" / "data" / "scholarships.json"
JS_FILE = ROOT / "app" / "static" / "js" / "student-eligibility.js"


def _load_schemes():
    return {s["scheme_id"]: s for s in json.loads(DATA_PATH.read_text(encoding="utf-8"))}


def _minimal_scheme(income_criteria=None, income_slabs=None):
    elig = {}
    if income_criteria is not None:
        elig["income_criteria"] = income_criteria
    if income_slabs is not None:
        elig["income_slabs"] = income_slabs
    return {
        "scheme_id": 9001,
        "name": "Boundary Test Scheme",
        "department": "Test",
        "category": "Test",
        "category_label": "Test",
        "selection_type": "standard",
        "eligibility": elig,
    }


class EligibilityPhase1IncomeTests(unittest.TestCase):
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

    def test_all_four_explicit_comparison_operators_at_minus1_exact_plus1(self):
        cases = [
            ({"min": 250000, "min_op": "gt"}, 249999, MATCH_STATUS_FAILS_VERIFIED),
            ({"min": 250000, "min_op": "gt"}, 250000, MATCH_STATUS_FAILS_VERIFIED),
            ({"min": 250000, "min_op": "gt"}, 250001, MATCH_STATUS_PASSES_VERIFIED),
            ({"min": 250000, "min_op": "gte"}, 249999, MATCH_STATUS_FAILS_VERIFIED),
            ({"min": 250000, "min_op": "gte"}, 250000, MATCH_STATUS_PASSES_VERIFIED),
            ({"min": 250000, "min_op": "gte"}, 250001, MATCH_STATUS_PASSES_VERIFIED),
            ({"max": 800000, "max_op": "lt"}, 799999, MATCH_STATUS_PASSES_VERIFIED),
            ({"max": 800000, "max_op": "lt"}, 800000, MATCH_STATUS_FAILS_VERIFIED),
            ({"max": 800000, "max_op": "lt"}, 800001, MATCH_STATUS_FAILS_VERIFIED),
            ({"max": 75000, "max_op": "lte"}, 74999, MATCH_STATUS_PASSES_VERIFIED),
            ({"max": 75000, "max_op": "lte"}, 75000, MATCH_STATUS_PASSES_VERIFIED),
            ({"max": 75000, "max_op": "lte"}, 75001, MATCH_STATUS_FAILS_VERIFIED),
        ]
        for criteria, income, expected_status in cases:
            with self.subTest(criteria=criteria, income=income):
                result = evaluate_eligibility_statuses(
                    {"income": income}, [_minimal_scheme(income_criteria=criteria)]
                )[0]
                self.assertEqual(result["match_status"], expected_status)

    def test_real_scheme_boundaries_1_2_27_31(self):
        base = {
            "domicile": "Maharashtra",
            "caste": "SC",
            "religion": "Buddhist",
            "gender": "Male",
            "course_level": "UG",
            "course_type": "Technical",
            "applicant_type": "Day Scholar",
            "admission_type": "Regular",
            "disability": False,
            "disability_percentage": 0,
            "employment_status": "Unemployed",
            "percentage": 75,
            "gap_years": 0,
        }

        # Scheme 1: <= 250000
        for income, should_fail in ((249999, False), (250000, False), (250001, True)):
            res = evaluate_eligibility_statuses({**base, "income": income}, [self.schemes[1]])[0]
            self.assertEqual("income_criteria" in res["failed_verified_rules"], should_fail)

        # Scheme 2: strictly > 250000
        for income, should_fail in ((249999, True), (250000, True), (250001, False)):
            res = evaluate_eligibility_statuses({**base, "income": income}, [self.schemes[2]])[0]
            self.assertEqual("income_criteria" in res["failed_verified_rules"], should_fail)

        # Scheme 27: strictly < 800000
        med_base = {**base, "caste": "Open", "course_type": "Professional"}
        for income, should_fail in ((799999, False), (800000, True), (800001, True)):
            res = evaluate_eligibility_statuses({**med_base, "income": income}, [self.schemes[27]])[0]
            self.assertEqual("income_criteria" in res["failed_verified_rules"], should_fail)

        # Scheme 31 (Eklavya): <= 75000
        ek_base = {**base, "course_level": "PG", "course_type": "Non-Professional"}
        for income, should_fail in ((74999, False), (75000, False), (75001, True)):
            res = evaluate_eligibility_statuses({**ek_base, "income": income}, [self.schemes[31]])[0]
            self.assertEqual("income_criteria" in res["failed_verified_rules"], should_fail)

    def test_income_slabs_mutually_exclusive_and_require_ssc_status(self):
        for sid, caste in ((6, "SC"), (11, "ST")):
            scheme = self.schemes[sid]
            base = {
                "domicile": "Maharashtra",
                "caste": caste,
                "course_level": "ITI",
                "course_type": "Vocational",
                "applicant_type": "Day Scholar",
                "admission_type": "CAP",
                "disability": False,
                "disability_percentage": 0,
                "employment_status": "Unemployed",
                "percentage": 60,
                "gap_years": 0,
            }

            # Missing SSC status must yield needs_student_information
            missing = evaluate_eligibility_statuses(
                {**base, "income": 200000, "ssc_status": None}, [scheme]
            )[0]
            self.assertEqual(missing["match_status"], MATCH_STATUS_NEEDS_STUDENT_INFO)
            self.assertIn("ssc_status", missing["missing_student_info"])

            # SSC Pass boundaries
            s_250k = evaluate_eligibility_statuses(
                {**base, "income": 250000, "ssc_status": "Pass"}, [scheme]
            )[0]
            self.assertEqual(s_250k["failed_verified_rules"], [])
            self.assertEqual(
                s_250k["matched_income_slab"]["benefit"],
                "As per Government Of India Post-Matric Scholarship",
            )

            s_250k_plus1 = evaluate_eligibility_statuses(
                {**base, "income": 250001, "ssc_status": "Pass"}, [scheme]
            )[0]
            self.assertEqual(s_250k_plus1["failed_verified_rules"], [])
            self.assertEqual(
                s_250k_plus1["matched_income_slab"]["benefit"],
                "100% Course Fee Reimbursement",
            )

            s_800k = evaluate_eligibility_statuses(
                {**base, "income": 800000, "ssc_status": "Pass"}, [scheme]
            )[0]
            self.assertEqual(s_800k["failed_verified_rules"], [])
            self.assertEqual(s_800k["matched_income_slab"]["min"], 250000)

            s_800k_plus1 = evaluate_eligibility_statuses(
                {**base, "income": 800001, "ssc_status": "Pass"}, [scheme]
            )[0]
            self.assertEqual(s_800k_plus1["match_status"], MATCH_STATUS_FAILS_VERIFIED)
            self.assertEqual(s_800k_plus1["failed_verified_rules"], ["income_slabs"])

            # SSC Fail boundaries
            f_800k = evaluate_eligibility_statuses(
                {**base, "income": 800000, "ssc_status": "Fail"}, [scheme]
            )[0]
            self.assertEqual(f_800k["failed_verified_rules"], [])
            self.assertEqual(f_800k["matched_income_slab"]["ssc_status"], "Fail")

            f_800k_plus1 = evaluate_eligibility_statuses(
                {**base, "income": 800001, "ssc_status": "Fail"}, [scheme]
            )[0]
            self.assertEqual(f_800k_plus1["match_status"], MATCH_STATUS_FAILS_VERIFIED)
            self.assertEqual(f_800k_plus1["failed_verified_rules"], ["income_slabs"])

    def test_no_blanket_8_lakh_limit_for_slabs(self):
        scheme = _minimal_scheme(
            income_slabs=[
                {"min": None, "max": 1200000, "max_op": "lte", "benefit": "Test"},
            ]
        )
        res = evaluate_eligibility_statuses({"income": 1000000}, [scheme])[0]
        self.assertEqual(res["match_status"], MATCH_STATUS_PASSES_VERIFIED)
        self.assertEqual(res["matched_income_slab"]["max"], 1200000)

    def test_overlapping_slabs_require_official_verification(self):
        scheme = _minimal_scheme(
            income_slabs=[
                {"min": None, "max": 300000, "max_op": "lte", "benefit": "A"},
                {"min": 250000, "min_op": "gte", "max": 500000, "max_op": "lte", "benefit": "B"},
            ]
        )
        res = evaluate_eligibility_statuses({"income": 250000}, [scheme])[0]
        self.assertEqual(res["match_status"], MATCH_STATUS_NEEDS_OFFICIAL_VERIFICATION)
        self.assertIn("income_slabs", res["unverified_conditions"])

    def test_unresolved_income_schemes_never_filter_on_income(self):
        for sid in (3, 13, 14, 18, 19, 20, 22, 28, 40, 42, 43, 45):
            with self.subTest(scheme_id=sid):
                res = evaluate_eligibility_statuses(
                    {"income": 5000000}, [self.schemes[sid]]
                )[0]
                self.assertNotIn("income_criteria", res["failed_verified_rules"])
                self.assertIn("income_criteria", res["unverified_conditions"])

    def test_schemes_3_20_28_40_have_no_premature_max_op_and_skip_income(self):
        for sid in (3, 20, 28, 40):
            with self.subTest(scheme_id=sid):
                scheme = self.schemes[sid]
                self.assertEqual(
                    scheme.get("rule_evidence", {}).get("income_criteria"),
                    "needs_official_verification",
                )
                ic = scheme["eligibility"]["income_criteria"]
                self.assertNotIn("max_op", ic)
                # Neither high income nor missing income may trigger failure/missing on income_criteria.
                high = evaluate_eligibility_statuses({"income": 5000000}, [scheme])[0]
                self.assertNotIn("income_criteria", high["failed_verified_rules"])
                self.assertIn("income_criteria", high["unverified_conditions"])
                missing = evaluate_eligibility_statuses({"income": None}, [scheme])[0]
                self.assertNotIn("income", missing["missing_student_info"])
                self.assertNotIn("income_criteria", missing["failed_verified_rules"])

    def test_scheme_40_income_alone_cannot_reject_while_alternative_branch_unverified(self):
        scheme = self.schemes[40]
        base = {
            "domicile": "Maharashtra",
            "caste": "Open",
            "course_level": "UG",
            "course_type": "Professional",
            "applicant_type": "Hosteller",
            "admission_type": "CAP",
            "disability": False,
            "disability_percentage": 0,
            "employment_status": "Unemployed",
            "percentage": 75,
            "gap_years": 0,
        }
        res = evaluate_eligibility_statuses({**base, "income": 1500000}, [scheme])[0]
        self.assertEqual(res["match_status"], MATCH_STATUS_NEEDS_OFFICIAL_VERIFICATION)
        self.assertEqual(res["failed_verified_rules"], [])
        self.assertIn("income_criteria", res["unverified_conditions"])
        self.assertIn("special_condition", res["unverified_conditions"])

    def test_income_validation_endpoints_zero_and_ten_crore(self):
        client = self._client()
        base_payload = {
            "domicile": "Maharashtra",
            "caste": "Open",
            "religion": "Hindu",
            "gender": "Male",
            "course": "PG-MA",
            "admission_type": "Regular",
            "year": 1,
            "percentage": 75,
            "gap_years": 0,
            "applicant_type": "Day Scholar",
            "disability": False,
            "disability_percentage": 0,
            "employment_status": "Unemployed",
        }
        for valid_income in (0, MAX_ANNUAL_INCOME):
            with self.subTest(valid_income=valid_income):
                resp = client.post(
                    "/student/check_eligibility",
                    json={**base_payload, "income": valid_income},
                )
                self.assertEqual(resp.status_code, 200)
                self.assertTrue(resp.get_json()["success"])
        over_limit = client.post(
            "/student/check_eligibility",
            json={**base_payload, "income": MAX_ANNUAL_INCOME + 1},
        )
        self.assertEqual(over_limit.status_code, 400)
        self.assertIn("form validation limit", over_limit.get_json()["message"])

    def test_route_preserves_exact_income_and_validates_bad_values(self):
        client = self._client()
        base_payload = {
            "domicile": "Maharashtra",
            "caste": "Open",
            "religion": "Hindu",
            "gender": "Male",
            "course": "PG-MA",
            "admission_type": "Regular",
            "year": 1,
            "percentage": 75,
            "gap_years": 0,
            "applicant_type": "Day Scholar",
            "disability": False,
            "disability_percentage": 0,
            "employment_status": "Unemployed",
        }

        # Exact income 74999 reaches Eklavya (scheme 31) unchanged and passes income check.
        ok = client.post("/student/check_eligibility", json={**base_payload, "income": 74999})
        self.assertEqual(ok.status_code, 200)
        by_id = {r["scheme_id"]: r for r in ok.get_json()["match_results"]}
        self.assertNotIn("income_criteria", by_id[31]["failed_verified_rules"])

        # Exact income 75001 fails Eklavya (scheme 31).
        over = client.post("/student/check_eligibility", json={**base_payload, "income": 75001})
        self.assertEqual(over.status_code, 200)
        by_id_over = {r["scheme_id"]: r for r in over.get_json()["match_results"]}
        self.assertIn("income_criteria", by_id_over[31]["failed_verified_rules"])

        # Missing income yields needs_student_information on verified income-gated schemes.
        missing = client.post("/student/check_eligibility", json={**base_payload, "income": None})
        self.assertEqual(missing.status_code, 200)
        by_id_missing = {r["scheme_id"]: r for r in missing.get_json()["match_results"]}
        self.assertEqual(by_id_missing[31]["match_status"], MATCH_STATUS_NEEDS_STUDENT_INFO)
        self.assertIn("income", by_id_missing[31]["missing_student_info"])

        # Invalid, negative, fractional, boolean, and out-of-range incomes rejected with 400.
        for bad_income in (-1, 1000.5, "1,00,000", "abc", True, MAX_ANNUAL_INCOME + 1):
            with self.subTest(bad_income=bad_income):
                resp = client.post(
                    "/student/check_eligibility", json={**base_payload, "income": bad_income}
                )
                self.assertEqual(resp.status_code, 400)
                self.assertFalse(resp.get_json()["success"])

        # Invalid ssc_status rejected with 400.
        bad_ssc = client.post(
            "/student/check_eligibility",
            json={**base_payload, "income": 100000, "ssc_status": "Maybe"},
        )
        self.assertEqual(bad_ssc.status_code, 400)

    @unittest.skipUnless(shutil.which("node"), "node is required to execute JS test")
    def test_frontend_sends_exact_income_and_rejects_invalid_values(self):
        script = r"""
const assert = require('assert');
const fs = require('fs');
const vm = require('vm');

const src = fs.readFileSync(process.argv[1], 'utf8');
let lastPayload = null;
let lastToast = null;
const values = {
  'elig-domicile': 'mh',
  'elig-caste': 'Open',
  'elig-religion': 'Hindu',
  'elig-gender': 'Male',
  'elig-income': '74999',
  'elig-ssc-status': 'Pass',
  'elig-employment': 'Unemployed',
  'elig-course': 'PG-MA',
  'elig-admission': 'Regular',
  'elig-year': '1',
  'elig-percent': '75',
  'elig-gap': 'none',
  'elig-applicant': 'DayScholar',
  'elig-disability': 'no',
  'elig-disability-percent': '',
};

const sandbox = {
  document: {
    querySelector: () => null,
    querySelectorAll: () => [],
    getElementById: (id) => ({
      value: values[id] ?? '',
      style: {},
      classList: { add() {}, remove() {} },
      focus() {},
      innerHTML: '',
      offsetHeight: 0,
    }),
    addEventListener() {},
  },
  window: { scrollTo() {} },
  setTimeout: () => {},
  showToast: (msg) => { lastToast = msg; },
  fetch: async (url, opts) => {
    lastPayload = JSON.parse(opts.body);
    return {
      ok: true,
      json: async () => ({ success: true, eligible_schemes: [] }),
    };
  },
  console,
};
vm.runInNewContext(src, sandbox, { filename: 'student-eligibility.js' });

(async () => {
  await sandbox.runEligibilityCheck({ preventDefault() {} });
  assert.strictEqual(lastPayload.income, 74999);
  assert.strictEqual(lastPayload.ssc_status, 'Pass');

  for (const bad of ['-10', '1000.5', '1,00,000', '100000001']) {
    lastPayload = null;
    lastToast = null;
    values['elig-income'] = bad;
    await sandbox.runEligibilityCheck({ preventDefault() {} });
    assert.strictEqual(lastPayload, null, 'Should reject ' + bad);
    assert(lastToast, 'Should show toast for ' + bad);
  }
})().catch(err => { console.error(err); process.exit(1); });
"""
        proc = subprocess.run(
            ["node", "-e", script, str(JS_FILE)],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(
            proc.returncode,
            0,
            f"JS test failed:\nSTDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}",
        )


if __name__ == "__main__":
    unittest.main()
