"""Focused regression tests for Phase 3A critical input validation and silent default fixes."""
import json
import math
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

from app.routes import student as student_module
from app.routes.student import student_bp
import re
from app.utils import (
    MATCH_STATUS_FAILS_VERIFIED,
    MATCH_STATUS_NEEDS_OFFICIAL_VERIFICATION,
    MATCH_STATUS_NEEDS_STUDENT_INFO,
    MATCH_STATUS_PASSES_VERIFIED,
    MAX_ANNUAL_INCOME,
    evaluate_eligibility_statuses,
)

DATA_PATH = ROOT / "app" / "static" / "data" / "scholarships.json"
JS_PATH = ROOT / "app" / "static" / "js" / "student-eligibility.js"


class EligibilityPhase3AInputValidationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.schemes = json.loads(DATA_PATH.read_text(encoding="utf-8"))
        cls.by_id = {s["scheme_id"]: s for s in cls.schemes}
        cls.app = Flask(__name__)
        cls.app.config["SECRET_KEY"] = "test-only-secret"
        cls.app.register_blueprint(student_bp)

    def _client(self):
        client = self.app.test_client()
        with client.session_transaction() as sess:
            sess["role"] = "student"
            sess["user_id"] = 1
        return client

    def _valid_payload(self, **overrides):
        payload = {
            "domicile": "Maharashtra",
            "caste": "Open",
            "religion": "Hindu",
            "gender": "Male",
            "income": 100000,
            "ssc_status": "Pass",
            "employment_status": "Unemployed",
            "course": "UG-BE-BTech",
            "admission_type": "CAP",
            "year": 1,
            "percentage": 75,
            "gap_years": 0,
            "applicant_type": "Hosteller",
            "disability": False,
            "disability_percentage": 0,
        }
        payload.update(overrides)
        return payload

    def test_blank_gap_years_never_defaults_to_zero_on_schemes_15_23_to_28_40_41(self):
        client = self._client()
        # Scheme 15 (School 11th/12th, VJNT, max_gap_years=0)
        resp_15 = client.post(
            "/student/check_eligibility",
            json=self._valid_payload(
                course="School-11-12",
                year=None,
                current_class="11th",
                caste="VJNT",
                admission_type="Regular",
                ssc_percentage=80,
                gap_years=None,
            ),
        )
        self.assertEqual(resp_15.status_code, 200)
        r15 = {r["scheme_id"]: r for r in resp_15.get_json()["match_results"]}[15]
        self.assertEqual(r15["match_status"], MATCH_STATUS_NEEDS_STUDENT_INFO)
        self.assertIn("gap_years", r15["missing_student_info"])

        # Schemes 23-28, 40, 41 (max_gap_years=2)
        for sid, course in (
            (23, "UG-BE-BTech"),
            (24, "UG-BE-BTech"),
            (25, "UG-MBBS"),
            (26, "UG-MBBS"),
            (27, "UG-MBBS"),
            (28, "UG-MBBS"),
            (40, "UG-BE-BTech"),
            (41, "UG-BA"),
        ):
            with self.subTest(scheme_id=sid):
                resp = client.post(
                    "/student/check_eligibility",
                    json=self._valid_payload(
                        course=course,
                        gender="Female",
                        gap_years="",
                    ),
                )
                self.assertEqual(resp.status_code, 200)
                item = {r["scheme_id"]: r for r in resp.get_json()["match_results"]}[sid]
                self.assertEqual(item["match_status"], MATCH_STATUS_NEEDS_STUDENT_INFO)
                self.assertIn("gap_years", item["missing_student_info"])

    def test_disability_yes_blank_40_and_below_40_on_scheme_5(self):
        client = self._client()

        # Blank disability_percentage when disability=True -> needs_student_information (NOT 40!)
        for blank_pct in (None, ""):
            with self.subTest(disability_percentage=blank_pct):
                resp = client.post(
                    "/student/check_eligibility",
                    json=self._valid_payload(disability=True, disability_percentage=blank_pct),
                )
                self.assertEqual(resp.status_code, 200)
                r5 = {r["scheme_id"]: r for r in resp.get_json()["match_results"]}[5]
                self.assertEqual(r5["match_status"], MATCH_STATUS_NEEDS_STUDENT_INFO)
                self.assertIn("disability_percentage", r5["missing_student_info"])
                self.assertNotIn("minimum_disability_percentage", r5["failed_verified_rules"])

        # Exact 40% passes the threshold
        resp_40 = client.post(
            "/student/check_eligibility",
            json=self._valid_payload(disability=True, disability_percentage=40),
        )
        self.assertEqual(resp_40.status_code, 200)
        r5_40 = {r["scheme_id"]: r for r in resp_40.get_json()["match_results"]}[5]
        self.assertEqual(r5_40["failed_verified_rules"], [])
        self.assertEqual(r5_40["missing_student_info"], [])
        self.assertEqual(r5_40["match_status"], MATCH_STATUS_NEEDS_OFFICIAL_VERIFICATION)

        # Below 40% fails minimum_disability_percentage
        resp_39 = client.post(
            "/student/check_eligibility",
            json=self._valid_payload(disability=True, disability_percentage=39.99),
        )
        self.assertEqual(resp_39.status_code, 200)
        r5_39 = {r["scheme_id"]: r for r in resp_39.get_json()["match_results"]}[5]
        self.assertEqual(r5_39["match_status"], MATCH_STATUS_FAILS_VERIFIED)
        self.assertEqual(r5_39["failed_verified_rules"], ["minimum_disability_percentage"])

    def test_route_rejects_malformed_values_with_400_and_no_500(self):
        client = self._client()
        bad_cases = [
            # Non-object JSON body
            ("RAW_LIST", []),
            # Percentages (generic + disability + academic)
            ("percentage", -0.1),
            ("percentage", 100.1),
            ("percentage", "abc"),
            ("percentage", "NaN"),
            ("percentage", "Infinity"),
            ("percentage", "-Infinity"),
            ("percentage", True),
            ("disability_percentage", -1),
            ("disability_percentage", 101),
            ("disability_percentage", "abc"),
            ("disability_percentage", "NaN"),
            ("disability_percentage", "Infinity"),
            ("disability_percentage", False),
            ("ssc_percentage", -5),
            ("hsc_percentage", 120),
            ("graduation_percentage", "NaN"),
            # Gap years
            ("gap_years", -1),
            ("gap_years", 1.5),
            ("gap_years", "abc"),
            ("gap_years", "NaN"),
            ("gap_years", "Infinity"),
            ("gap_years", True),
            # Income
            ("income", -1),
            ("income", 100.5),
            ("income", "NaN"),
            ("income", "Infinity"),
            ("income", "abc"),
            ("income", True),
            ("income", MAX_ANNUAL_INCOME + 1),
            # Year
            ("year", 0),
            ("year", 6),
            ("year", "abc"),
            ("year", True),
            # Categorical & boolean fields
            ("disability", "maybe"),
            ("disability", 1),
            ("gender", "Unknown"),
            ("domicile", "Mars"),
            ("caste", "InvalidCaste"),
            ("religion", "InvalidReligion"),
            ("admission_type", "Management"),
            ("applicant_type", "Dependent"),
            ("employment_status", "Retired"),
        ]
        for field, bad_val in bad_cases:
            with self.subTest(field=field, bad_val=bad_val):
                if field == "RAW_LIST":
                    resp = client.post("/student/check_eligibility", json=bad_val)
                else:
                    resp = client.post(
                        "/student/check_eligibility",
                        json=self._valid_payload(**{field: bad_val}),
                    )
                self.assertEqual(resp.status_code, 400)
                self.assertFalse(resp.get_json()["success"])

    def test_matcher_never_crashes_on_invalid_direct_inputs(self):
        dis_scheme = {
            "scheme_id": 9701,
            "name": "Disability Synthetic",
            "eligibility": {"disability_required": True, "minimum_disability_percentage": 40},
        }
        pct_scheme = {
            "scheme_id": 9702,
            "name": "Legacy Percent Synthetic",
            "eligibility": {"min_previous_percentage": 60},
        }
        gap_scheme = {
            "scheme_id": 9703,
            "name": "Gap Synthetic",
            "eligibility": {"max_gap_years": 2},
        }

        for bad in ("abc", -1, 105, math.nan, math.inf, -math.inf, True, None, ""):
            with self.subTest(pct_bad=bad):
                r_dis = evaluate_eligibility_statuses(
                    {"disability": True, "disability_percentage": bad}, [dis_scheme]
                )[0]
                self.assertEqual(r_dis["match_status"], MATCH_STATUS_NEEDS_STUDENT_INFO)
                self.assertIn("disability_percentage", r_dis["missing_student_info"])

                r_pct = evaluate_eligibility_statuses({"percentage": bad}, [pct_scheme])[0]
                self.assertEqual(r_pct["match_status"], MATCH_STATUS_NEEDS_STUDENT_INFO)
                self.assertIn("percentage", r_pct["missing_student_info"])

        for bad_gap in ("abc", -1, 1.5, math.nan, math.inf, -math.inf, True, None, ""):
            with self.subTest(gap_bad=bad_gap):
                r_gap = evaluate_eligibility_statuses({"gap_years": bad_gap}, [gap_scheme])[0]
                self.assertEqual(r_gap["match_status"], MATCH_STATUS_NEEDS_STUDENT_INFO)
                self.assertIn("gap_years", r_gap["missing_student_info"])

        # Invalid non-bool disability value must never be treated as True
        for bad_bool in ("maybe", "yes", 1, 0, None, ""):
            r_bool = evaluate_eligibility_statuses(
                {"disability": bad_bool, "disability_percentage": 50}, [dis_scheme]
            )[0]
            self.assertEqual(r_bool["match_status"], MATCH_STATUS_NEEDS_STUDENT_INFO)
            self.assertIn("disability", r_bool["missing_student_info"])

        # Valid direct inputs keep working
        self.assertEqual(
            evaluate_eligibility_statuses(
                {"disability": True, "disability_percentage": 40}, [dis_scheme]
            )[0]["match_status"],
            MATCH_STATUS_PASSES_VERIFIED,
        )
        self.assertEqual(
            evaluate_eligibility_statuses({"percentage": 60}, [pct_scheme])[0]["match_status"],
            MATCH_STATUS_PASSES_VERIFIED,
        )
        self.assertEqual(
            evaluate_eligibility_statuses({"gap_years": 2}, [gap_scheme])[0]["match_status"],
            MATCH_STATUS_PASSES_VERIFIED,
        )

    def test_valid_existing_form_submissions_and_optional_blanks_still_work(self):
        client = self._client()
        # Blank optional fields -> 200 (not rejected, not coerced)
        resp = client.post(
            "/student/check_eligibility",
            json={
                "domicile": "Maharashtra",
                "caste": "SC",
                "religion": "Buddhist",
                "gender": "Female",
                "income": 0,
                "employment_status": "Unemployed",
                "course": "UG-BE-BTech",
                "admission_type": "CAP",
                "applicant_type": "DayScholar",
                "year": 1,
                "gap_years": None,
                "percentage": None,
                "disability": False,
                "disability_percentage": 0,
            },
        )
        self.assertEqual(resp.status_code, 200)
        body = resp.get_json()
        self.assertTrue(body["success"])
        self.assertEqual(len(body["match_results"]), 45)
        by_id = {r["scheme_id"]: r for r in body["match_results"]}
        self.assertNotIn("income_criteria", by_id[1]["failed_verified_rules"])
        self.assertEqual(by_id[5]["match_status"], MATCH_STATUS_FAILS_VERIFIED)
        self.assertIn("disability_required", by_id[5]["failed_verified_rules"])

    @unittest.skipUnless(shutil.which("node"), "node is required to execute JS test")
    def test_frontend_removes_silent_gap_and_disability_defaults(self):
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
  'elig-income': '100000',
  'elig-ssc-status': 'Pass',
  'elig-employment': 'Unemployed',
  'elig-course': 'UG-BE-BTech',
  'elig-admission': 'CAP',
  'elig-year': '1',
  'elig-percent': '',
  'elig-gap': '',
  'elig-applicant': 'DayScholar',
  'elig-disability': 'yes',
  'elig-disability-percent': '',
};

const sandbox = {
  document: {
    querySelector: () => null,
    querySelectorAll: () => [],
    getElementById: (id) => ({
      id,
      get value() { return values[id] ?? ''; },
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
    return { ok: true, json: async () => ({ success: true, eligible_schemes: [] }) };
  },
  console,
};
vm.runInNewContext(src, sandbox, { filename: 'student-eligibility.js' });

(async () => {
  // Blank gap_years -> null; Disability=Yes with blank % -> true & null (NOT 40!)
  await sandbox.runEligibilityCheck({ preventDefault() {} });
  assert.strictEqual(lastPayload.gap_years, null);
  assert.strictEqual(lastPayload.disability, true);
  assert.strictEqual(lastPayload.disability_percentage, null);
  assert.strictEqual(lastPayload.percentage, null);

  // Explicit none -> 0; Disability=No -> false & 0
  values['elig-gap'] = 'none';
  values['elig-disability'] = 'no';
  lastPayload = null;
  await sandbox.runEligibilityCheck({ preventDefault() {} });
  assert.strictEqual(lastPayload.gap_years, 0);
  assert.strictEqual(lastPayload.disability, false);
  assert.strictEqual(lastPayload.disability_percentage, 0);

  // Separate '2' and '3plus' options (no ambiguous '2plus')
  values['elig-gap'] = '2';
  lastPayload = null;
  await sandbox.runEligibilityCheck({ preventDefault() {} });
  assert.strictEqual(lastPayload.gap_years, 2);

  values['elig-gap'] = '3plus';
  lastPayload = null;
  await sandbox.runEligibilityCheck({ preventDefault() {} });
  assert.strictEqual(lastPayload.gap_years, 3);

  values['elig-gap'] = '2plus';
  lastPayload = null;
  await sandbox.runEligibilityCheck({ preventDefault() {} });
  assert.strictEqual(lastPayload.gap_years, null);

  // Disability=Yes with explicit 40 -> 40; invalid 105 -> blocked with toast
  values['elig-disability'] = 'yes';
  values['elig-disability-percent'] = '40';
  lastPayload = null;
  await sandbox.runEligibilityCheck({ preventDefault() {} });
  assert.strictEqual(lastPayload.disability_percentage, 40);

  values['elig-disability-percent'] = '105';
  lastPayload = null;
  lastToast = null;
  await sandbox.runEligibilityCheck({ preventDefault() {} });
  assert.strictEqual(lastPayload, null);
  assert(lastToast && lastToast.includes('Disability percentage'));

  // Invalid legacy percentage -> blocked with toast
  values['elig-disability-percent'] = '40';
  values['elig-percent'] = '-5';
  lastPayload = null;
  lastToast = null;
  await sandbox.runEligibilityCheck({ preventDefault() {} });
  assert.strictEqual(lastPayload, null);
  assert(lastToast && lastToast.includes('Previous year percentage'));

  // Blank disability dropdown -> null & null
  values['elig-percent'] = '';
  values['elig-disability'] = '';
  lastPayload = null;
  await sandbox.runEligibilityCheck({ preventDefault() {} });
  assert.strictEqual(lastPayload.disability, null);
  assert.strictEqual(lastPayload.disability_percentage, null);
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
            f"JS test failed:\nSTDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}",
        )

    def test_gap_dropdown_distinguishes_2_from_3plus_and_fails_max_gap_2_schemes(self):
        html = (ROOT / "app" / "templates" / "student_dashboard.html").read_text(encoding="utf-8")
        match = re.search(r'<select[^>]*id="elig-gap"[^>]*>(.*?)</select>', html, re.S)
        self.assertIsNotNone(match)
        gap_opts = [v for v in re.findall(r'<option[^>]*value="([^"]*)"', match.group(1)) if v]
        self.assertEqual(gap_opts, ["none", "1", "2", "3plus"])
        self.assertNotIn("2plus", gap_opts)

        client = self._client()
        for sid, course in (
            (23, "UG-BE-BTech"),
            (24, "UG-BE-BTech"),
            (25, "UG-MBBS"),
            (26, "UG-MBBS"),
            (27, "UG-MBBS"),
            (28, "UG-MBBS"),
            (40, "UG-BE-BTech"),
            (41, "UG-BA"),
        ):
            with self.subTest(scheme_id=sid):
                # 3+ gap years (mapped to 3) MUST fail max_gap_years=2 on every scheme
                resp_3 = client.post(
                    "/student/check_eligibility",
                    json=self._valid_payload(course=course, gender="Female", gap_years=3),
                )
                self.assertEqual(resp_3.status_code, 200)
                r3 = {r["scheme_id"]: r for r in resp_3.get_json()["match_results"]}[sid]
                self.assertEqual(r3["match_status"], MATCH_STATUS_FAILS_VERIFIED)
                self.assertIn("max_gap_years", r3["failed_verified_rules"])

                # Exact 2 gap years is allowed by default inclusive max_gap_years=2 on all except S25 (strict < 2, Phase 3B.2)
                resp_2 = client.post(
                    "/student/check_eligibility",
                    json=self._valid_payload(course=course, gender="Female", gap_years=2),
                )
                self.assertEqual(resp_2.status_code, 200)
                r2 = {r["scheme_id"]: r for r in resp_2.get_json()["match_results"]}[sid]
                if sid == 25:
                    self.assertEqual(r2["match_status"], MATCH_STATUS_FAILS_VERIFIED)
                    self.assertIn("max_gap_years", r2["failed_verified_rules"])
                else:
                    self.assertNotIn("max_gap_years", r2["failed_verified_rules"])

    def test_backend_allowlists_match_html_options_and_js_transformations(self):
        html = (ROOT / "app" / "templates" / "student_dashboard.html").read_text(encoding="utf-8")

        def html_opts(select_id):
            m = re.search(rf'<select[^>]*id="{select_id}"[^>]*>(.*?)</select>', html, re.S)
            self.assertIsNotNone(m, f"Missing select #{select_id}")
            return [v for v in re.findall(r'<option[^>]*value="([^"]*)"', m.group(1)) if v]

        pairs = [
            ("elig-domicile", "_ALLOWED_DOMICILES", {"mh": "Maharashtra", "other": "Outside Maharashtra"}),
            ("elig-caste", "_ALLOWED_CASTES", None),
            ("elig-religion", "_ALLOWED_RELIGIONS", None),
            ("elig-gender", "_ALLOWED_GENDERS", None),
            ("elig-admission", "_ALLOWED_ADMISSION_TYPES", None),
            ("elig-admission-exam", "_ALLOWED_ADMISSION_EXAM_TYPES", None),
            ("elig-applicant", "_ALLOWED_APPLICANT_TYPES", {"DayScholar": "Day Scholar"}),
            ("elig-employment", "_ALLOWED_EMPLOYMENT_STATUSES", None),
            ("elig-class", "_ALLOWED_CLASSES", None),
            ("elig-stream", "_ALLOWED_STREAMS", None),
            ("elig-hsc-stream", "_ALLOWED_HSC_STREAMS", None),
            ("elig-grad-stream", "_ALLOWED_STREAMS", None),
        ]

        for select_id, map_name, js_xform in pairs:
            opts = html_opts(select_id)
            sent_values = [js_xform.get(o, o) if js_xform else o for o in opts]
            allowed_map = getattr(student_module, map_name)
            with self.subTest(select_id=select_id, map_name=map_name):
                self.assertEqual(
                    set(allowed_map.values()),
                    set(sent_values),
                    f"Allowlist mismatch for {select_id} vs {map_name}",
                )
                for sent in sent_values:
                    self.assertIn(sent.casefold(), allowed_map)

        # Every legitimate HSC stream succeeds; Law/Education are rejected for hsc_stream
        client = self._client()
        for ok_hsc in ("Science", "Arts", "Commerce", "Other", ""):
            resp = client.post(
                "/student/check_eligibility",
                json=self._valid_payload(hsc_stream=ok_hsc),
            )
            self.assertEqual(resp.status_code, 200)
        for bad_hsc in ("Law", "Education"):
            resp = client.post(
                "/student/check_eligibility",
                json=self._valid_payload(hsc_stream=bad_hsc),
            )
            self.assertEqual(resp.status_code, 400)


if __name__ == "__main__":
    unittest.main()
