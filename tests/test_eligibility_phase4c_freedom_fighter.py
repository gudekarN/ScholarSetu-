"""Focused regression tests for Phase 4C.1 Scheme 37 Freedom Fighter relationship."""
import json
import os
import re
import shutil
import subprocess
import sys
import unittest
from pathlib import Path

from flask import Flask

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.environ.setdefault("SECRET_KEY", "test-only-secret")
os.environ.setdefault("SUPERADMIN_PASSWORD_HASH", "test-only-hash")

from app.routes.student import (
    COURSE_MAP,
    _ALLOWED_FREEDOM_FIGHTER_RELATIONS,
    student_bp,
)
from app.utils import (
    MATCH_STATUS_FAILS_VERIFIED,
    MATCH_STATUS_NEEDS_OFFICIAL_VERIFICATION,
    MATCH_STATUS_NEEDS_STUDENT_INFO,
    MATCH_STATUS_PASSES_VERIFIED,
    evaluate_eligibility_statuses,
)

DATA_PATH = ROOT / "app" / "static" / "data" / "scholarships.json"
HTML_PATH = ROOT / "app" / "templates" / "student_dashboard.html"
JS_PATH = ROOT / "app" / "static" / "js" / "student-eligibility.js"

S37_DISPLAY_TEXT = "Applicant must be the Son, Daughter, Wife or Widow of a Freedom Fighter."
S37_DOCUMENTS = [
    "Freedom Fighter Certificate",
    "Current Year Fee Receipt",
    "Domicile Certificate",
    "Bonafide Certificate",
]
S37_UNRESOLVED = [
    "freedom_fighter_1965_broader_scope",
    "freedom_fighter_1965_income_limit",
    "freedom_fighter_1990_goa_liberation_extension",
]
S37_ALL_UNVERIFIED = S37_UNRESOLVED + ["additional_conditions"]
S37_ADDITIONAL_CONDITIONS = [
    "Applicable only for courses after 12th",
    "Students studying outside Maharashtra are not eligible",
]

_OMIT = object()


def _load_schemes():
    return {
        s["scheme_id"]: s
        for s in json.loads(DATA_PATH.read_text(encoding="utf-8"))
    }


def _profile(relation=_OMIT, **overrides):
    level, types, canonical, derived_stream = COURSE_MAP["UG-BE-BTech"]
    data = {
        "domicile": "Maharashtra",
        "caste": "Open",
        "religion": "Hindu",
        "gender": "Male",
        "income": 100000,
        "ssc_status": "Pass",
        "employment_status": "Unemployed",
        "course_code": "UG-BE-BTech",
        "course_level": level,
        "course_type": types[0] if types else None,
        "course_types": types,
        "canonical_courses": canonical,
        "current_class": None,
        "stream": derived_stream,
        "admission_type": "Regular",
        "admission_exam_type": None,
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
        "applicant_type": "Day Scholar",
        "is_dependent": None,
        "disability": False,
        "disability_percentage": 0,
    }
    if relation is not _OMIT:
        data["freedom_fighter_relation"] = relation
    data.update(overrides)
    return data


class EligibilityPhase4C1FreedomFighterTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.schemes = _load_schemes()
        cls.s37 = cls.schemes[37]
        cls.app = Flask(__name__)
        cls.app.config["SECRET_KEY"] = "test-only-secret"
        cls.app.register_blueprint(student_bp)

    def _client(self):
        client = self.app.test_client()
        with client.session_transaction() as sess:
            sess["role"] = "student"
            sess["user_id"] = 1
        return client

    def _route_payload(self, relation=_OMIT, **overrides):
        payload = {
            "domicile": "Maharashtra",
            "caste": "Open",
            "religion": "Hindu",
            "gender": "Male",
            "income": 100000,
            "ssc_status": "Pass",
            "employment_status": "Unemployed",
            "course": "UG-BE-BTech",
            "admission_type": "Regular",
            "year": 1,
            "percentage": 75,
            "gap_years": 0,
            "applicant_type": "Day Scholar",
            "disability": False,
            "disability_percentage": 0,
        }
        if relation is not _OMIT:
            payload["freedom_fighter_relation"] = relation
        payload.update(overrides)
        return payload

    def _s37_route_result(self, relation=_OMIT, **overrides):
        resp = self._client().post(
            "/student/check_eligibility",
            json=self._route_payload(relation=relation, **overrides),
        )
        self.assertEqual(resp.status_code, 200)
        body = resp.get_json()
        self.assertTrue(body["success"])
        return {r["scheme_id"]: r for r in body["match_results"]}[37]

    def test_accepted_relationships_pass_verified_rule_and_keep_verification_ceiling(self):
        for relation in ("Son", "Daughter", "Wife", "Widow"):
            with self.subTest(relation=relation):
                res = evaluate_eligibility_statuses(
                    _profile(relation=relation), [self.s37]
                )[0]
                self.assertEqual(res["failed_verified_rules"], [])
                self.assertEqual(res["missing_student_info"], [])
                self.assertNotIn("freedom_fighter_relation", res["unverified_conditions"])
                self.assertEqual(
                    res["match_status"], MATCH_STATUS_NEEDS_OFFICIAL_VERIFICATION
                )
                self.assertEqual(res["unverified_conditions"], S37_ALL_UNVERIFIED)
                self.assertEqual(
                    res["freedom_fighter_relation"]["display_text"], S37_DISPLAY_TEXT
                )

                route_res = self._s37_route_result(relation=relation)
                self.assertEqual(route_res["failed_verified_rules"], [])
                self.assertEqual(route_res["missing_student_info"], [])
                self.assertEqual(
                    route_res["match_status"], MATCH_STATUS_NEEDS_OFFICIAL_VERIFICATION
                )
                self.assertEqual(route_res["unverified_conditions"], S37_ALL_UNVERIFIED)
                self.assertEqual(
                    route_res["freedom_fighter_relation"]["display_text"],
                    S37_DISPLAY_TEXT,
                )

    def test_accepted_relationship_does_not_yield_fully_eligible_status(self):
        for relation in ("Son", "Daughter", "Wife", "Widow"):
            with self.subTest(relation=relation):
                res = evaluate_eligibility_statuses(
                    _profile(relation=relation), [self.s37]
                )[0]
                self.assertEqual(
                    res["match_status"], MATCH_STATUS_NEEDS_OFFICIAL_VERIFICATION
                )
                self.assertNotEqual(res["match_status"], MATCH_STATUS_PASSES_VERIFIED)
                self.assertNotIn("freedom_fighter_relation", res["failed_verified_rules"])
                self.assertNotIn("freedom_fighter_relation", res["missing_student_info"])
                for condition in S37_ALL_UNVERIFIED:
                    self.assertIn(condition, res["unverified_conditions"])

                route_res = self._s37_route_result(relation=relation)
                self.assertEqual(
                    route_res["match_status"], MATCH_STATUS_NEEDS_OFFICIAL_VERIFICATION
                )
                self.assertNotEqual(
                    route_res["match_status"], MATCH_STATUS_PASSES_VERIFIED
                )
                self.assertNotIn(
                    "freedom_fighter_relation", route_res["failed_verified_rules"]
                )
                self.assertNotIn(
                    "freedom_fighter_relation", route_res["missing_student_info"]
                )
                for condition in S37_ALL_UNVERIFIED:
                    self.assertIn(condition, route_res["unverified_conditions"])

    def test_none_or_not_applicable_fails_verified_rule(self):
        for relation in ("None", "Not applicable"):
            with self.subTest(direct_relation=relation):
                res = evaluate_eligibility_statuses(
                    _profile(relation=relation), [self.s37]
                )[0]
                self.assertEqual(res["match_status"], MATCH_STATUS_FAILS_VERIFIED)
                self.assertIn("freedom_fighter_relation", res["failed_verified_rules"])
                self.assertEqual(res["missing_student_info"], [])
                self.assertNotIn("freedom_fighter_relation", res["unverified_conditions"])
                self.assertEqual(res["unverified_conditions"], S37_ALL_UNVERIFIED)

        for relation in ("None", "Not applicable", "None / Not applicable"):
            with self.subTest(route_relation=relation):
                route_res = self._s37_route_result(relation=relation)
                self.assertEqual(route_res["match_status"], MATCH_STATUS_FAILS_VERIFIED)
                self.assertIn(
                    "freedom_fighter_relation", route_res["failed_verified_rules"]
                )
                self.assertEqual(route_res["missing_student_info"], [])
                self.assertEqual(route_res["unverified_conditions"], S37_ALL_UNVERIFIED)

    def test_missing_relationship_needs_student_information(self):
        for relation in (None, "", "   "):
            with self.subTest(direct_relation=relation):
                res = evaluate_eligibility_statuses(
                    _profile(relation=relation), [self.s37]
                )[0]
                self.assertEqual(res["match_status"], MATCH_STATUS_NEEDS_STUDENT_INFO)
                self.assertIn("freedom_fighter_relation", res["missing_student_info"])
                self.assertEqual(res["failed_verified_rules"], [])
                self.assertNotIn("freedom_fighter_relation", res["unverified_conditions"])
                self.assertEqual(res["unverified_conditions"], S37_ALL_UNVERIFIED)

        omitted_res = evaluate_eligibility_statuses(_profile(), [self.s37])[0]
        self.assertEqual(omitted_res["match_status"], MATCH_STATUS_NEEDS_STUDENT_INFO)
        self.assertIn("freedom_fighter_relation", omitted_res["missing_student_info"])
        self.assertEqual(omitted_res["unverified_conditions"], S37_ALL_UNVERIFIED)

        for relation in (_OMIT, "", "   "):
            with self.subTest(route_relation=relation):
                route_res = self._s37_route_result(relation=relation)
                self.assertEqual(
                    route_res["match_status"], MATCH_STATUS_NEEDS_STUDENT_INFO
                )
                self.assertIn(
                    "freedom_fighter_relation", route_res["missing_student_info"]
                )
                self.assertEqual(route_res["failed_verified_rules"], [])
                self.assertEqual(route_res["unverified_conditions"], S37_ALL_UNVERIFIED)

    def test_invalid_relationship_returns_http_400(self):
        client = self._client()
        for bad_relation in (
            "Cousin",
            "Grandson",
            "Brother",
            "Father",
            "Son/Daughter",
            1,
            ["Son"],
        ):
            with self.subTest(bad_relation=bad_relation):
                resp = client.post(
                    "/student/check_eligibility",
                    json=self._route_payload(relation=bad_relation),
                )
                self.assertEqual(resp.status_code, 400)
                body = resp.get_json()
                self.assertFalse(body["success"])
                self.assertIn("Freedom Fighter relationship", body["message"])

    def test_scheme_30_is_dependent_behaviour_unchanged_with_new_field(self):
        s30 = self.schemes[30]
        expected = (
            (True, MATCH_STATUS_NEEDS_OFFICIAL_VERIFICATION, False, False),
            (False, MATCH_STATUS_FAILS_VERIFIED, True, False),
            (None, MATCH_STATUS_NEEDS_STUDENT_INFO, False, True),
        )
        for relation in ("Daughter", "None", None):
            for is_dependent, status, should_fail, should_miss in expected:
                with self.subTest(relation=relation, is_dependent=is_dependent):
                    res = evaluate_eligibility_statuses(
                        _profile(
                            relation=relation,
                            is_dependent=is_dependent,
                        ),
                        [s30],
                    )[0]
                    self.assertEqual(res["match_status"], status)
                    self.assertEqual(
                        "applicant_types" in res["failed_verified_rules"], should_fail
                    )
                    self.assertEqual(
                        "is_dependent" in res["missing_student_info"], should_miss
                    )
                    self.assertNotIn(
                        "freedom_fighter_relation", res["failed_verified_rules"]
                    )
                    self.assertNotIn(
                        "freedom_fighter_relation", res["missing_student_info"]
                    )
                    self.assertIsNone(res["freedom_fighter_relation"])

        client = self._client()
        resp = client.post(
            "/student/check_eligibility",
            json=self._route_payload(
                relation="Daughter",
                is_dependent=True,
                applicant_type="Day Scholar",
            ),
        )
        self.assertEqual(resp.status_code, 200)
        r30 = {r["scheme_id"]: r for r in resp.get_json()["match_results"]}[30]
        self.assertNotIn("is_dependent", r30["missing_student_info"])
        self.assertNotIn("applicant_types", r30["failed_verified_rules"])
        self.assertIsNone(r30["freedom_fighter_relation"])

        resp_false = client.post(
            "/student/check_eligibility",
            json=self._route_payload(
                relation="Daughter",
                is_dependent=False,
                applicant_type="Day Scholar",
            ),
        )
        self.assertEqual(resp_false.status_code, 200)
        r30_false = {r["scheme_id"]: r for r in resp_false.get_json()["match_results"]}[30]
        self.assertIn("applicant_types", r30_false["failed_verified_rules"])

        resp_missing = client.post(
            "/student/check_eligibility",
            json=self._route_payload(relation="Daughter"),
        )
        self.assertEqual(resp_missing.status_code, 200)
        r30_missing = {r["scheme_id"]: r for r in resp_missing.get_json()["match_results"]}[30]
        self.assertEqual(r30_missing["match_status"], MATCH_STATUS_NEEDS_STUDENT_INFO)
        self.assertIn("is_dependent", r30_missing["missing_student_info"])
        self.assertNotIn("freedom_fighter_relation", r30_missing["failed_verified_rules"])
        self.assertNotIn("freedom_fighter_relation", r30_missing["missing_student_info"])
        self.assertIsNone(r30_missing["freedom_fighter_relation"])

    def test_other_44_schemes_unaffected_by_freedom_fighter_relation(self):
        scheme_list = list(self.schemes.values())
        base_results = evaluate_eligibility_statuses(_profile(relation=None), scheme_list)
        self.assertEqual(len(base_results), 45)
        for relation in ("Son", "Daughter", "Wife", "Widow", "None", "Not applicable", ""):
            relation_results = evaluate_eligibility_statuses(
                _profile(relation=relation), scheme_list
            )
            self.assertEqual(len(relation_results), 45)
            for base, with_relation in zip(base_results, relation_results):
                sid = base["scheme_id"]
                if sid == 37:
                    continue
                with self.subTest(relation=relation, scheme_id=sid):
                    self.assertEqual(with_relation["match_status"], base["match_status"])
                    self.assertEqual(
                        with_relation["failed_verified_rules"], base["failed_verified_rules"]
                    )
                    self.assertEqual(
                        with_relation["missing_student_info"], base["missing_student_info"]
                    )
                    self.assertEqual(
                        with_relation["unverified_conditions"], base["unverified_conditions"]
                    )
                    self.assertIsNone(with_relation["freedom_fighter_relation"])
                    self.assertNotIn(
                        "freedom_fighter_relation", self.schemes[sid]["eligibility"]
                    )

    def test_scheme_37_json_metadata_evidence_and_unresolved_conditions(self):
        elig = self.s37["eligibility"]
        self.assertIsNone(elig["special_condition"])
        relation_rule = elig["freedom_fighter_relation"]
        self.assertEqual(
            relation_rule["accepted"], ["Son", "Daughter", "Wife", "Widow"]
        )
        self.assertEqual(
            relation_rule["not_applicable"], ["None", "Not applicable"]
        )
        self.assertEqual(relation_rule["display_text"], S37_DISPLAY_TEXT)
        self.assertEqual(relation_rule["evidence"]["status"], "verified")
        self.assertIn("MIS 1465-H", relation_rule["evidence"]["source"])
        self.assertIn("23.11.1965", relation_rule["evidence"]["source"])
        self.assertEqual(self.s37["documents_required"], S37_DOCUMENTS)
        self.assertEqual(elig["income_criteria"], {"min": None, "max": None})
        self.assertEqual(elig["additional_conditions"], S37_ADDITIONAL_CONDITIONS)
        self.assertEqual(self.s37["unverified_conditions"], S37_UNRESOLVED)
        self.assertEqual(
            self.s37["rule_evidence"],
            {
                "freedom_fighter_relation": "verified",
                "freedom_fighter_1965_broader_scope": "needs_official_verification",
                "freedom_fighter_1965_income_limit": "needs_official_verification",
                "freedom_fighter_1990_goa_liberation_extension": "needs_official_verification",
            },
        )
        # Broader 1965 categories / income / Goa extension are not activated.
        accepted_lower = {v.casefold() for v in relation_rule["accepted"]}
        for excluded in ("self", "adopted", "step", "grandchild", "grandchildren"):
            self.assertNotIn(excluded, accepted_lower)
        self.assertNotIn("income_limit", elig)
        self.assertNotIn("study_location", elig)

    def test_html_form_has_dedicated_field_and_allowlist_parity(self):
        html = HTML_PATH.read_text(encoding="utf-8")
        match = re.search(
            r'<select[^>]*id="elig-freedom-fighter-relation"[^>]*>(.*?)</select>',
            html,
            re.S,
        )
        self.assertIsNotNone(match)
        self.assertIn('name="freedom_fighter_relation"', match.group(0))
        option_values = [
            v for v in re.findall(r'<option[^>]*value="([^"]*)"', match.group(1)) if v
        ]
        self.assertEqual(
            option_values, ["Son", "Daughter", "Wife", "Widow", "None"]
        )
        self.assertIn("None / Not applicable", match.group(1))
        self.assertEqual(
            set(_ALLOWED_FREEDOM_FIGHTER_RELATIONS.values()),
            set(option_values),
        )
        for option in option_values:
            self.assertIn(option.casefold(), _ALLOWED_FREEDOM_FIGHTER_RELATIONS)
        for alias in ("not applicable", "none / not applicable"):
            self.assertEqual(_ALLOWED_FREEDOM_FIGHTER_RELATIONS[alias], "None")

        # Existing is_dependent field remains unchanged.
        dependent_match = re.search(
            r'<select[^>]*id="elig-dependent"[^>]*>(.*?)</select>', html, re.S
        )
        self.assertIsNotNone(dependent_match)
        dependent_opts = [
            v
            for v in re.findall(
                r'<option[^>]*value="([^"]*)"', dependent_match.group(1)
            )
            if v
        ]
        self.assertEqual(dependent_opts, ["yes", "no"])

    @unittest.skipUnless(shutil.which("node"), "node is required to execute JS test")
    def test_frontend_js_payload_visibility_and_result_explanation(self):
        script = r"""
const assert = require('assert');
const fs = require('fs');
const vm = require('vm');

const src = fs.readFileSync(process.argv[1], 'utf8');
const values = {
  'elig-domicile': 'mh',
  'elig-caste': 'Open',
  'elig-religion': 'Hindu',
  'elig-gender': 'Male',
  'elig-income': '100000',
  'elig-ssc-status': 'Pass',
  'elig-employment': 'Unemployed',
  'elig-course': 'UG-BE-BTech',
  'elig-admission': 'Regular',
  'elig-year': '1',
  'elig-percent': '',
  'elig-gap': 'none',
  'elig-applicant': 'DayScholar',
  'elig-dependent': 'yes',
  'elig-freedom-fighter-relation': 'Daughter',
  'elig-disability': 'no',
  'elig-disability-percent': '',
};
let lastPayload = null;
const elements = {};
function getEl(id) {
  if (!elements[id]) {
    elements[id] = {
      id,
      get value() { return values[id] ?? ''; },
      innerHTML: '',
      textContent: '',
      style: {},
      classList: { add() {}, remove() {} },
      insertAdjacentHTML(pos, html) { this.innerHTML += html; },
      scrollIntoView() {},
      addEventListener() {},
      focus() {},
      offsetHeight: 0,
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
  showToast: () => {},
  fetch: async (url, opts) => {
    lastPayload = JSON.parse(opts.body);
    return { ok: true, json: async () => ({ success: true, eligible_schemes: [] }) };
  },
  console,
};
vm.runInNewContext(src, sandbox, { filename: 'student-eligibility.js' });

assert.strictEqual(sandbox.getFreedomFighterRelationVisibility('UG-BE-BTech'), true);
assert.strictEqual(sandbox.getFreedomFighterRelationVisibility('PG-MA'), true);
assert.strictEqual(sandbox.getFreedomFighterRelationVisibility('School-11-12'), false);
assert.strictEqual(sandbox.getFreedomFighterRelationVisibility('Diploma-Engg'), false);
assert.strictEqual(sandbox.getFreedomFighterRelationVisibility('ITI'), false);

(async () => {
  await sandbox.runEligibilityCheck({ preventDefault() {} });
  assert.strictEqual(lastPayload.freedom_fighter_relation, 'Daughter');
  assert.strictEqual(lastPayload.is_dependent, true);

  values['elig-freedom-fighter-relation'] = '';
  lastPayload = null;
  await sandbox.runEligibilityCheck({ preventDefault() {} });
  assert.strictEqual(lastPayload.freedom_fighter_relation, null);

  values['elig-course'] = 'School-11-12';
  values['elig-admission'] = 'Regular';
  values['elig-class'] = '11th';
  values['elig-year'] = '';
  values['elig-freedom-fighter-relation'] = 'Daughter';
  lastPayload = null;
  await sandbox.runEligibilityCheck({ preventDefault() {} });
  assert.strictEqual(lastPayload.freedom_fighter_relation, null);

  const card = {
    scheme_id: 37,
    name: 'Education Concession to the Children Freedom Fighter',
    department: 'Directorate of Higher Education',
    selection_type: 'standard',
    match_status: 'needs_official_verification',
    match_status_label: 'Needs official verification',
    unverified_conditions: [
      'freedom_fighter_1965_broader_scope',
      'freedom_fighter_1965_income_limit',
      'freedom_fighter_1990_goa_liberation_extension',
      'additional_conditions',
    ],
    failed_verified_rules: [],
    missing_student_info: [],
    matched_income_slab: null,
    benefits: null,
    seat_quota: null,
    additional_conditions: [
      'Applicable only for courses after 12th',
      'Students studying outside Maharashtra are not eligible',
    ],
    freedom_fighter_relation: {
      accepted: ['Son', 'Daughter', 'Wife', 'Widow'],
      not_applicable: ['None', 'Not applicable'],
      display_text: 'Applicant must be the Son, Daughter, Wife or Widow of a Freedom Fighter.',
    },
    dependent_on: [],
    documents_required: [
      'Freedom Fighter Certificate',
      'Current Year Fee Receipt',
      'Domicile Certificate',
      'Bonafide Certificate',
    ],
    official_link: null,
  };
  sandbox.renderResults({
    success: true,
    eligible_schemes: [card],
    match_results: [card],
    match_status_summary: {
      passes_verified_rules: 0,
      needs_student_information: 0,
      needs_official_verification: 1,
      fails_verified_rule: 0,
    },
  });
  const stackHtml = getEl('elig-cards-stack').innerHTML;
  assert(
    stackHtml.includes('Applicant must be the Son, Daughter, Wife or Widow of a Freedom Fighter.'),
    'Result card must show the exact Freedom Fighter relationship requirement'
  );
  assert(
    stackHtml.includes('Freedom Fighter Certificate'),
    'Document checklist must keep Freedom Fighter Certificate visible'
  );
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


if __name__ == "__main__":
    unittest.main()
