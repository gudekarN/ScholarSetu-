"""Contract test verifying student-eligibility.js honors Phase 0 match statuses and Phase 3C.1 grouping."""
import json
from pathlib import Path
import shutil
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.utils import MATCH_STATUS_LABELS, evaluate_eligibility_statuses

JS_FILE = ROOT / "app" / "static" / "js" / "student-eligibility.js"
SCHOLARSHIPS_JSON = ROOT / "app" / "static" / "data" / "scholarships.json"


def _run_js(script, payload=None):
    return subprocess.run(
        ["node", "-e", script, str(JS_FILE)],
        input=json.dumps(payload) if payload is not None else None,
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
    )


@unittest.skipUnless(shutil.which("node"), "node is required to execute JS contract test")
class EligibilityUiStatusTests(unittest.TestCase):
    def test_frontend_never_claims_confirmed_eligibility_for_unverified_or_incomplete_schemes(self):
        script = r"""
const assert = require('assert');
const fs = require('fs');
const vm = require('vm');

const src = fs.readFileSync(process.argv[1], 'utf8');
const elements = {};
function getEl(id) {
  if (!elements[id]) {
    elements[id] = {
      id,
      value: '',
      innerHTML: '',
      textContent: '',
      style: {},
      classList: { add() {}, remove() {} },
      insertAdjacentHTML(pos, html) { this.innerHTML += html; },
      scrollIntoView() {},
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
  console,
};
vm.runInNewContext(src, sandbox, { filename: 'student-eligibility.js' });

// 1. Standard scheme with needs_official_verification
const unverifiedCard = sandbox.buildSchemeCard({
  scheme_id: 37,
  name: 'Freedom Fighter Concession',
  department: 'DHE',
  selection_type: 'standard',
  match_status: 'needs_official_verification',
  match_status_label: 'Needs official verification',
  unverified_conditions: ['special_condition', 'additional_conditions'],
}, {});
assert(!unverifiedCard.includes('You are eligible'), 'Must not say You are eligible');
assert(unverifiedCard.includes('Needs official verification'));
assert(unverifiedCard.includes('result-card status-needs-verification'));
assert(!unverifiedCard.includes('near-miss'));
assert(unverifiedCard.includes('#d97706'));
assert(unverifiedCard.includes('Special eligibility condition'));
assert(unverifiedCard.includes('Additional official conditions'));

// 2. Merit & CAP distinctions preserved on needs_official_verification
const meritBadge = sandbox.buildBadge('merit_based', 'needs_official_verification', 'Needs official verification');
assert(!meritBadge.includes('You are eligible'));
assert(meritBadge.includes('Needs official verification'));
assert(meritBadge.includes('merit/ranking selection'));

const capBadge = sandbox.buildBadge('cap_dependent', 'needs_official_verification', 'Needs official verification');
assert(!capBadge.includes('You are eligible'));
assert(capBadge.includes('Needs official verification'));
assert(capBadge.includes('CAP seat dependent'));

// 3. needs_student_information
const missingCard = sandbox.buildSchemeCard({
  scheme_id: 4,
  name: 'Merit Scheme',
  department: 'SJSA',
  selection_type: 'standard',
  match_status: 'needs_student_information',
  match_status_label: 'Needs student information',
  unverified_conditions: [],
}, {});
assert(!missingCard.includes('You are eligible'));
assert(missingCard.includes('Needs student information'));
assert(missingCard.includes('status-needs-student-info'));
assert(missingCard.includes('#3b82f6'));

// 4. fails_verified_rule
const failedCard = sandbox.buildSchemeCard({
  scheme_id: 99,
  name: 'Failed Scheme',
  department: 'Test',
  selection_type: 'standard',
  match_status: 'fails_verified_rule',
  match_status_label: 'Fails a verified rule',
  unverified_conditions: [],
}, {});
assert(!failedCard.includes('You are eligible'));
assert(failedCard.includes('Fails a verified rule'));
assert(failedCard.includes('status-fails-verified'));
assert(failedCard.includes('#dc2626'));

// 5. passes_verified_rules
const passedCard = sandbox.buildSchemeCard({
  scheme_id: 100,
  name: 'Passed Scheme',
  department: 'Test',
  selection_type: 'standard',
  match_status: 'passes_verified_rules',
  match_status_label: 'Passes verified rules',
  unverified_conditions: [],
}, {});
assert(!passedCard.includes('You are eligible'));
assert(passedCard.includes('Passes verified rules'));
assert(passedCard.includes('result-card status-passes-verified'));
assert(!passedCard.includes('near-miss'));
assert(passedCard.includes('#22c55e'));

// 6. Fallback with missing match_status stays safe
const fallbackBadge = sandbox.buildBadge('standard', undefined, undefined);
assert(!fallbackBadge.includes('You are eligible'));
assert(fallbackBadge.includes('Needs official verification'));

// 7. renderResults heading avoids confirmed eligibility claim when unverified schemes exist
sandbox.renderResults({
  success: true,
  eligible_schemes: [
    {
      scheme_id: 37,
      name: 'Freedom Fighter Concession',
      department: 'DHE',
      selection_type: 'standard',
      match_status: 'needs_official_verification',
      match_status_label: 'Needs official verification',
      unverified_conditions: ['special_condition'],
    },
  ],
});
assert(
  getEl('elig-results-count').innerHTML.includes('official verification required'),
  'Heading must indicate official verification required'
);
assert(
  !getEl('elig-results-count').innerHTML.includes('match your profile'),
  'Heading must not say match your profile for unverified schemes'
);
assert(
  !getEl('elig-cards-stack').innerHTML.includes('You are eligible'),
  'Rendered stack must not claim You are eligible'
);
"""
        proc = _run_js(script)
        self.assertEqual(
            proc.returncode,
            0,
            f"JS contract test failed:\nSTDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}",
        )

    def test_render_results_displays_all_four_statuses_and_all_45_schemes_once(self):
        with open(SCHOLARSHIPS_JSON, "r", encoding="utf-8") as f:
            scholarships = json.load(f)

        inputs = {
            "domicile": "Maharashtra",
            "caste": "OBC",
            "religion": "Hindu",
            "income": 150000,
            "ssc_status": "pass",
            "course_code": "UG-BE-BTech",
            "course_level": "UG",
            "course_type": "Professional",
            "course_types": ["Professional", "Technical"],
            "canonical_courses": ["BE", "BTech"],
            "stream": "Engineering",
            "admission_type": "CAP",
            "admission_exam_type": "CET",
            "year": 2,
            "percentage": 75.0,
            "gap_years": None,
            "applicant_type": "DayScholar",
            "is_dependent": None,
            "disability": False,
            "disability_percentage": None,
            "gender": "Male",
            "employment_status": "NotWorking",
            "institution_authority_verified": False,
        }
        match_results = evaluate_eligibility_statuses(inputs, scholarships)
        summary = {status: 0 for status in MATCH_STATUS_LABELS}
        for item in match_results:
            summary[item["match_status"]] += 1
        eligible_schemes = [
            item for item in match_results
            if not item["failed_verified_rules"] and not item["missing_student_info"]
        ]

        # Confirm real evaluation produces hidden schemes that Phase 3C.1 must now render
        self.assertEqual(len(match_results), 45)
        self.assertGreater(summary["needs_student_information"], 0)
        self.assertGreater(summary["fails_verified_rule"], 0)

        payload = {
            "success": True,
            "eligible_schemes": eligible_schemes,
            "match_results": match_results,
            "match_status_summary": summary,
        }

        script = r"""
const assert = require('assert');
const fs = require('fs');
const vm = require('vm');

const src = fs.readFileSync(process.argv[1], 'utf8');
const payload = JSON.parse(fs.readFileSync(0, 'utf8'));
const elements = {};
function getEl(id) {
  if (!elements[id]) {
    elements[id] = {
      id,
      value: '',
      innerHTML: '',
      textContent: '',
      style: {},
      classList: { add() {}, remove() {} },
      insertAdjacentHTML(pos, html) { this.innerHTML += html; },
      scrollIntoView() {},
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
  console,
};
vm.runInNewContext(src, sandbox, { filename: 'student-eligibility.js' });

sandbox.renderResults(payload);
const countHtml = getEl('elig-results-count').innerHTML;
const stackHtml = getEl('elig-cards-stack').innerHTML;

const statuses = [
  'passes_verified_rules',
  'needs_student_information',
  'needs_official_verification',
  'fails_verified_rule',
];

// All four status groups and accurate counts exist
for (const status of statuses) {
  const expected = payload.match_status_summary[status];
  const pillRe = new RegExp(`data-status-count="${status}"[\\s\\S]*?<strong[^>]*>${expected}</strong>`);
  assert(pillRe.test(countHtml), `Missing or wrong summary pill count for ${status}: expected ${expected}`);

  const groupCountRe = new RegExp(`data-group-count="${status}"[^>]*>${expected}</span>`);
  assert(groupCountRe.test(stackHtml), `Missing or wrong group header count for ${status}: expected ${expected}`);
}

// First three groups open by default; fails_verified_rule collapsed by default and expandable (<details>)
for (const openStatus of ['passes_verified_rules', 'needs_student_information', 'needs_official_verification']) {
  const openRe = new RegExp(`<details[^>]*data-status-group="${openStatus}"[^>]*\\bopen\\b`);
  assert(openRe.test(stackHtml), `${openStatus} group should be open by default`);
}
const failTagMatch = stackHtml.match(/<details[^>]*data-status-group="fails_verified_rule"[^>]*>/);
assert(failTagMatch, 'fails_verified_rule must render as an expandable <details> element');
assert(!/\bopen\b/.test(failTagMatch[0]), 'fails_verified_rule must be collapsed by default');
assert(stackHtml.includes('Click to expand'), 'Collapsed failed group must indicate it can be expanded');

// All 45 scholarships appear exactly once
const cardIds = [...stackHtml.matchAll(/id="result-card-(\d+)"/g)].map(m => Number(m[1]));
assert.strictEqual(cardIds.length, 45, `Expected 45 rendered cards, got ${cardIds.length}`);
assert.strictEqual(new Set(cardIds).size, 45, 'Duplicate scholarship cards detected');
for (let id = 1; id <= 45; id++) {
  assert(cardIds.includes(id), `Missing scholarship card for scheme_id=${id}`);
}

// No misleading confirmed eligibility copy
assert(!stackHtml.includes('You are eligible'));
assert(!countHtml.includes('You are eligible'));
assert(!countHtml.includes('match your profile'));
"""
        proc = _run_js(script, payload)
        self.assertEqual(
            proc.returncode,
            0,
            f"All-45 UI contract test failed:\nSTDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}",
        )

    def test_deduplication_and_dependency_lookup_outside_eligible_schemes(self):
        script = r"""
const assert = require('assert');
const fs = require('fs');
const vm = require('vm');

const src = fs.readFileSync(process.argv[1], 'utf8');
const elements = {};
function getEl(id) {
  if (!elements[id]) {
    elements[id] = {
      id,
      value: '',
      innerHTML: '',
      textContent: '',
      style: {},
      classList: { add() {}, remove() {} },
      insertAdjacentHTML(pos, html) { this.innerHTML += html; },
      scrollIntoView() {},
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
  console,
};
vm.runInNewContext(src, sandbox, { filename: 'student-eligibility.js' });

const prereqFailed = {
  scheme_id: 1,
  name: 'Post-Matric Prerequisite Scheme',
  department: 'SJSA',
  selection_type: 'standard',
  match_status: 'fails_verified_rule',
  match_status_label: 'Fails a verified rule',
  unverified_conditions: [],
};
const prereqMissing = {
  scheme_id: 12,
  name: 'ST Maintenance Prerequisite',
  department: 'TDD',
  selection_type: 'standard',
  match_status: 'needs_student_information',
  match_status_label: 'Needs student information',
  unverified_conditions: [],
};
const dependentScheme = {
  scheme_id: 3,
  name: 'Dependent Scheme A',
  department: 'SJSA',
  selection_type: 'standard',
  match_status: 'passes_verified_rules',
  match_status_label: 'Passes verified rules',
  dependent_on: [1, 12],
  unverified_conditions: [],
};
const unverifiedScheme = {
  scheme_id: 37,
  name: 'Unverified Scheme',
  department: 'DHE',
  selection_type: 'standard',
  match_status: 'needs_official_verification',
  match_status_label: 'Needs official verification',
  unverified_conditions: ['special_condition'],
};

sandbox.renderResults({
  success: true,
  // eligible_schemes intentionally excludes scheme 1 and scheme 12
  eligible_schemes: [dependentScheme, unverifiedScheme],
  // Include a duplicate entry for scheme 3 to confirm deduplication
  match_results: [prereqFailed, prereqMissing, dependentScheme, dependentScheme, unverifiedScheme],
  match_status_summary: {
    passes_verified_rules: 1,
    needs_student_information: 1,
    needs_official_verification: 1,
    fails_verified_rule: 1,
  },
});

const stackHtml = getEl('elig-cards-stack').innerHTML;
const cardIds = [...stackHtml.matchAll(/id="result-card-(\d+)"/g)].map(m => Number(m[1]));
assert.deepStrictEqual(cardIds.sort((a, b) => a - b), [1, 3, 12, 37], 'Each scheme must appear once');

// Dependency notice resolves names of schemes outside eligible_schemes
assert(stackHtml.includes('Post-Matric Prerequisite Scheme'), 'Must resolve failed prerequisite name');
assert(stackHtml.includes('ST Maintenance Prerequisite'), 'Must resolve needs_student_information prerequisite name');

// Distinct status classes rendered
assert(stackHtml.includes('status-passes-verified'));
assert(stackHtml.includes('status-needs-student-info'));
assert(stackHtml.includes('status-needs-verification'));
assert(stackHtml.includes('status-fails-verified'));
assert(!stackHtml.includes('You are eligible'));
"""
        proc = _run_js(script)
        self.assertEqual(
            proc.returncode,
            0,
            f"Deduplication/dependency test failed:\nSTDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}",
        )

    def test_mismatched_status_summary_uses_local_group_counts(self):
        with open(SCHOLARSHIPS_JSON, "r", encoding="utf-8") as f:
            scholarships = json.load(f)

        inputs = {
            "domicile": "Maharashtra",
            "caste": "OBC",
            "religion": "Hindu",
            "income": 150000,
            "ssc_status": "pass",
            "course_code": "UG-BE-BTech",
            "course_level": "UG",
            "course_type": "Professional",
            "course_types": ["Professional", "Technical"],
            "canonical_courses": ["BE", "BTech"],
            "stream": "Engineering",
            "admission_type": "CAP",
            "admission_exam_type": "CET",
            "year": 2,
            "percentage": 75.0,
            "gap_years": None,
            "applicant_type": "DayScholar",
            "is_dependent": None,
            "disability": False,
            "disability_percentage": None,
            "gender": "Male",
            "employment_status": "NotWorking",
            "institution_authority_verified": False,
        }
        match_results = evaluate_eligibility_statuses(inputs, scholarships)
        local_counts = {status: 0 for status in MATCH_STATUS_LABELS}
        for item in match_results:
            local_counts[item["match_status"]] += 1

        # Build a corrupted summary that still sums to 45 but has two wrong individual counts
        bad_summary = dict(local_counts)
        self.assertGreater(local_counts["fails_verified_rule"], 0)
        bad_summary["passes_verified_rules"] += 1
        bad_summary["fails_verified_rule"] -= 1
        self.assertEqual(sum(bad_summary.values()), 45)
        self.assertNotEqual(bad_summary["passes_verified_rules"], local_counts["passes_verified_rules"])
        self.assertNotEqual(bad_summary["fails_verified_rule"], local_counts["fails_verified_rule"])

        payload = {
            "success": True,
            "match_results": match_results,
            "match_status_summary": bad_summary,
            "expected_counts": local_counts,
        }

        script = r"""
const assert = require('assert');
const fs = require('fs');
const vm = require('vm');

const src = fs.readFileSync(process.argv[1], 'utf8');
const payload = JSON.parse(fs.readFileSync(0, 'utf8'));
const elements = {};
function getEl(id) {
  if (!elements[id]) {
    elements[id] = {
      id,
      value: '',
      innerHTML: '',
      textContent: '',
      style: {},
      classList: { add() {}, remove() {} },
      insertAdjacentHTML(pos, html) { this.innerHTML += html; },
      scrollIntoView() {},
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
  console,
};
vm.runInNewContext(src, sandbox, { filename: 'student-eligibility.js' });

sandbox.renderResults(payload);
const countHtml = getEl('elig-results-count').innerHTML;
const stackHtml = getEl('elig-cards-stack').innerHTML;

for (const status of Object.keys(payload.expected_counts)) {
  const expected = payload.expected_counts[status];
  const pillRe = new RegExp(`data-status-count="${status}"[\\s\\S]*?<strong[^>]*>${expected}</strong>`);
  assert(pillRe.test(countHtml), `Expected local summary pill count ${expected} for ${status}`);

  const groupCountRe = new RegExp(`data-group-count="${status}"[^>]*>${expected}</span>`);
  assert(groupCountRe.test(stackHtml), `Expected local group header count ${expected} for ${status}`);
}
"""
        proc = _run_js(script, payload)
        self.assertEqual(
            proc.returncode,
            0,
            f"Mismatched summary regression test failed:\nSTDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}",
        )

    def test_phase_3c2_missing_info_failed_rules_income_slabs_and_unverified_labels(self):
        script = r"""
const assert = require('assert');
const fs = require('fs');
const vm = require('vm');

const src = fs.readFileSync(process.argv[1], 'utf8');
const elements = {};
function getEl(id) {
  if (!elements[id]) {
    elements[id] = {
      id,
      value: '',
      innerHTML: '',
      textContent: '',
      style: {},
      classList: { add() {}, remove() {} },
      insertAdjacentHTML(pos, html) { this.innerHTML += html; },
      scrollIntoView() {},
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
  console,
};
vm.runInNewContext(src, sandbox, { filename: 'student-eligibility.js' });

// 1. Multiple missing fields with human-readable labels and deduplication
const missingHtml = sandbox.buildMissingStudentInfo([
  'income', 'ssc_status', 'disability_percentage', 'is_dependent',
  'admission_exam_type', 'hsc_math_percentage', 'hsc_physics_percentage',
  'income', '  ', null,
]);
assert(missingHtml.includes('missing-info-block'));
assert(missingHtml.includes('Annual family income (in ₹)'));
assert(missingHtml.includes('SSC Pass / Fail status'));
assert(missingHtml.includes('Disability percentage'));
assert(missingHtml.includes('Dependent status'));
assert(missingHtml.includes('Entrance / merit admission basis (CET / NEET / Merit)'));
assert(missingHtml.includes('HSC Mathematics percentage'));
assert(missingHtml.includes('HSC Physics percentage'));
assert.strictEqual(
  (missingHtml.match(/Annual family income \(in ₹\)/g) || []).length,
  1,
  'Duplicate missing fields must be deduplicated'
);
assert(!missingHtml.includes('You are eligible'));

// 2. Multiple verified rejection reasons without invented thresholds
const failedHtml = sandbox.buildFailedVerifiedRules([
  'admission_types', 'max_gap_years', 'eligible_directorates',
  'income_criteria', 'min_percentage_by_stream', 'admission_types',
]);
assert(failedHtml.includes('failed-rules-block'));
assert(failedHtml.includes('Admission process or entrance/merit basis does not meet the scheme requirement'));
assert(failedHtml.includes("Gap years exceed the scheme&#39;s verified limit") || failedHtml.includes("Gap years exceed the scheme's verified limit"));
assert(failedHtml.includes("Course directorate does not match the scheme's governing directorate"));
assert(failedHtml.includes('Annual family income is outside the verified limit'));
assert(failedHtml.includes('Graduation percentage does not meet the required threshold for the selected graduation stream'));
assert(!failedHtml.includes('2 years'));
assert(!failedHtml.includes('₹8,00,000'));
assert(!failedHtml.includes('You are eligible'));

// 3. Card containing both failed rules and missing info displays both in order
const combinedCard = sandbox.buildSchemeCard({
  scheme_id: 26,
  name: 'Medical Hostel Scheme',
  department: 'DMER',
  selection_type: 'standard',
  match_status: 'fails_verified_rule',
  match_status_label: 'Fails a verified rule',
  failed_verified_rules: ['income_criteria'],
  missing_student_info: ['gap_years', 'course_code'],
  unverified_conditions: ['special_categories'],
  matched_income_slab: null,
}, {});
const idxFail = combinedCard.indexOf('failed-rules-block');
const idxMiss = combinedCard.indexOf('missing-info-block');
const idxUnv = combinedCard.indexOf('unverified-conditions-block');
assert(idxFail > 0 && idxMiss > idxFail && idxUnv > idxMiss, 'Expected order: failed -> missing -> unverified');
assert(combinedCard.includes('Gap years'));
assert(combinedCard.includes('Exact course selection'));
assert(!combinedCard.includes('matched-income-slab-block'));
assert(!combinedCard.includes('You are eligible'));

// 4. All three actual income slab configurations (Schemes 6 & 11)
const slab1 = sandbox.buildMatchedIncomeSlab({
  min: null, min_op: null, max: 250000, max_op: 'lte',
  ssc_status: 'Pass', condition: 'SSC Pass',
  benefit: 'As per Government Of India Post-Matric Scholarship',
});
assert(slab1.includes('matched-income-slab-block'));
assert(slab1.includes('SSC Pass'));
assert(slab1.includes('Up to ₹2,50,000'));
assert(slab1.includes('As per Government Of India Post-Matric Scholarship'));

const slab2 = sandbox.buildMatchedIncomeSlab({
  min: 250000, min_op: 'gt', max: 800000, max_op: 'lte',
  ssc_status: 'Pass', condition: 'SSC Pass',
  benefit: '100% Course Fee Reimbursement',
});
assert(slab2.includes('Above ₹2,50,000 and up to ₹8,00,000'), `Got: ${slab2}`);
assert(!slab2.includes('₹2,50,000 or more'), 'Strict gt must not say or more');
assert(slab2.includes('100% Course Fee Reimbursement'));

const slab3 = sandbox.buildMatchedIncomeSlab({
  min: null, min_op: null, max: 800000, max_op: 'lte',
  ssc_status: 'Fail', condition: 'SSC Fail',
  benefit: '100% Course Fee Reimbursement',
});
assert(slab3.includes('SSC Fail'));
assert(slab3.includes('Up to ₹8,00,000'));
assert(slab3.includes('100% Course Fee Reimbursement'));

// 5. Explicit gt / gte / lt / lte formatting
assert.strictEqual(sandbox.formatIncomeBound(250000, 'gt', 'min'), 'Above ₹2,50,000');
assert.strictEqual(sandbox.formatIncomeBound(250000, 'gte', 'min'), '₹2,50,000 or more');
assert.strictEqual(sandbox.formatIncomeBound(250000, null, 'min'), '₹2,50,000 or more');
assert.strictEqual(sandbox.formatIncomeBound(800000, 'lt', 'max'), 'Below ₹8,00,000');
assert.strictEqual(sandbox.formatIncomeBound(800000, 'lte', 'max'), 'Up to ₹8,00,000');
assert.strictEqual(sandbox.formatIncomeBound(800000, null, 'max'), 'Up to ₹8,00,000');
assert.strictEqual(sandbox.formatIncomeBound(800000, 'gt', 'max'), '');
assert.strictEqual(sandbox.formatIncomeBound(-100, 'lte', 'max'), '');
assert.strictEqual(sandbox.formatIncomeBound('250000', 'lte', 'max'), '');

// 6. Null, empty and invalid income slabs render nothing
for (const bad of [null, undefined, {}, [], 'invalid', 123, { min: 'bad', max: -1 }]) {
  assert.strictEqual(sandbox.buildMatchedIncomeSlab(bad), '', `Expected empty for ${JSON.stringify(bad)}`);
}

// 6b. Invalid bound paired with valid bound omits the entire income-range row (no partial range)
const badMinGoodMax = sandbox.buildMatchedIncomeSlab({
  min: 'invalid', min_op: 'gt', max: 800000, max_op: 'lte',
  condition: 'SSC Pass', ssc_status: 'Pass',
  benefit: '100% Course Fee Reimbursement',
});
assert(!badMinGoodMax.includes('Income range:'), 'Must omit entire income-range row when lower bound is invalid');
assert(!badMinGoodMax.includes('₹8,00,000'), 'Must not display partial upper bound');
assert(badMinGoodMax.includes('SSC Pass'));
assert(badMinGoodMax.includes('100% Course Fee Reimbursement'));

const goodMinBadMaxOp = sandbox.buildMatchedIncomeSlab({
  min: 250000, min_op: 'gt', max: 800000, max_op: 'gt',
  condition: 'SSC Pass', ssc_status: 'Pass',
  benefit: '100% Course Fee Reimbursement',
});
assert(!goodMinBadMaxOp.includes('Income range:'), 'Must omit entire income-range row when upper operator is invalid');
assert(!goodMinBadMaxOp.includes('₹2,50,000'), 'Must not display partial lower bound');

// 6c. Equivalent condition and ssc_status do not duplicate; conflicting values both stay visible
const sameCondSsc = sandbox.buildMatchedIncomeSlab({
  min: null, max: 250000, max_op: 'lte',
  condition: 'SSC Pass', ssc_status: 'Pass',
});
assert.strictEqual((sameCondSsc.match(/SSC Pass/g) || []).length, 1, 'Equivalent condition/ssc_status must not duplicate');
assert(!sameCondSsc.includes('SSC status:'));

const conflictingCondSsc = sandbox.buildMatchedIncomeSlab({
  min: null, max: 250000, max_op: 'lte',
  condition: 'SSC Pass', ssc_status: 'Fail',
});
assert(conflictingCondSsc.includes('<strong>Condition:</strong> SSC Pass'), 'Conflicting condition must remain visible');
assert(conflictingCondSsc.includes('<strong>SSC status:</strong> SSC Fail'), 'Conflicting ssc_status must remain visible');

const distinctCondSsc = sandbox.buildMatchedIncomeSlab({
  min: null, max: 250000, max_op: 'lte',
  condition: 'Special renewal case', ssc_status: '<script>Fail</script>',
});
assert(distinctCondSsc.includes('Special renewal case'));
assert(distinctCondSsc.includes('&lt;script&gt;Fail&lt;/script&gt;'));
assert(!distinctCondSsc.includes('<script>'));

// 7. All six newly supported unverified condition keys
const expectedUnverified = {
  eligible_directorates: 'Governing directorate / institution authority (needs official verification)',
  subject_min_percentages: 'Subject-wise minimum percentage (needs official verification)',
  hsc_stream: 'HSC qualifying stream (collected for reference, not independently verified)',
  course_levels: 'Eligible course level / track (needs official verification)',
  course_types: 'Eligible course category / type (needs official verification)',
  min_previous_percentage: 'Minimum previous exam percentage (needs official verification)',
};
for (const [k, label] of Object.entries(expectedUnverified)) {
  assert.strictEqual(sandbox.formatUnverifiedCondition(k), label, `Wrong label for ${k}`);
}

// 8. Unknown rule-key fallbacks & prototype key safety
assert(sandbox.formatMissingStudentInfo('future_field_xyz').includes('requires verification'));
assert(sandbox.formatFailedRule('future_rule_xyz').includes('requires manual verification'));
assert(sandbox.formatUnverifiedCondition('future_cond_xyz').includes('requires official verification'));
assert(sandbox.formatUnverifiedCondition('toString').includes('requires official verification'));
assert(sandbox.formatFailedRule('constructor').includes('requires manual verification'));
assert(sandbox.formatMissingStudentInfo('hasOwnProperty').includes('requires verification'));

// 9. HTML / XSS escaping for dynamic values
const xssMissing = sandbox.buildMissingStudentInfo(['<script>alert(1)</script>']);
assert(!xssMissing.includes('<script>'));
assert(xssMissing.includes('&lt;script&gt;'));

const xssFailed = sandbox.buildFailedVerifiedRules(['<img src=x onerror=alert(1)>']);
assert(!xssFailed.includes('<img'));
assert(xssFailed.includes('&lt;img'));

const xssSlab = sandbox.buildMatchedIncomeSlab({
  min: null, max: 250000, max_op: 'lte',
  condition: '<b>SSC Pass</b>',
  benefit: '<script>evil()</script>',
});
assert(!xssSlab.includes('<script>'));
assert(!xssSlab.includes('<b>SSC Pass</b>'));
assert(xssSlab.includes('&lt;script&gt;evil()&lt;/script&gt;'));

// 10. Older / unexpected API fields handled safely without errors
const legacyCard = sandbox.buildSchemeCard({
  scheme_id: 77,
  name: 'Legacy Scheme',
  department: 'DHE',
  selection_type: 'standard',
  match_status: 'passes_verified_rules',
  match_status_label: 'Passes verified rules',
}, {});
assert(legacyCard.includes('Legacy Scheme'));
assert(!legacyCard.includes('missing-info-block'));
assert(!legacyCard.includes('failed-rules-block'));
assert(!legacyCard.includes('matched-income-slab-block'));
assert(!legacyCard.includes('You are eligible'));
assert.strictEqual(sandbox.buildMissingStudentInfo('not-an-array'), '');
assert.strictEqual(sandbox.buildFailedVerifiedRules({ bad: true }), '');
assert.strictEqual(sandbox.buildMissingStudentInfo(null), '');
assert.strictEqual(sandbox.buildFailedVerifiedRules(undefined), '');
"""
        proc = _run_js(script)
        self.assertEqual(
            proc.returncode,
            0,
            f"Phase 3C.2 UI contract test failed:\nSTDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}",
        )

    def test_phase_3c3_banner_lifecycle_error_cleanup_status_classes_and_placeholders(self):
        dashboard_html = (ROOT / "app" / "templates" / "student_dashboard.html").read_text(encoding="utf-8")
        css_text = (ROOT / "app" / "static" / "css" / "student-eligibility.css").read_text(encoding="utf-8")

        # 9. Dashboard HTML has no outdated placeholder count, mojibake, or income-bracket text
        self.assertNotIn("3</span> scholarships match your profile", dashboard_html)
        self.assertNotIn("match your profile", dashboard_html)
        self.assertNotIn("✍", dashboard_html)
        self.assertNotIn("Check Manually", dashboard_html)
        self.assertNotIn("Almost eligible", dashboard_html)
        self.assertNotIn("income bracket", dashboard_html.lower())
        self.assertIn("Submit the form to check your scholarship eligibility.", dashboard_html)
        self.assertIn('id="elig-results"', dashboard_html)
        self.assertIn('id="elig-results-count"', dashboard_html)
        self.assertIn('id="elig-cards-stack"', dashboard_html)

        # CSS defines all four distinct status card/badge classes and accessible incompatibility banner
        for cls in (
            ".result-card.status-passes-verified",
            ".result-card.status-needs-student-info",
            ".result-card.status-needs-verification",
            ".result-card.status-fails-verified",
            ".badge-passes-verified",
            ".badge-needs-student-info",
            ".badge-needs-verification",
            ".badge-fails-verified",
            ".incompat-banner",
        ):
            self.assertIn(cls, css_text, f"Missing CSS rule for {cls}")
        self.assertNotIn(".elig-results-count span {", css_text)

        script = r"""
const assert = require('assert');
const fs = require('fs');
const vm = require('vm');

const src = fs.readFileSync(process.argv[1], 'utf8');
const elements = {};
const banners = [];

function getEl(id) {
  if (!elements[id]) {
    elements[id] = {
      id,
      value: '',
      innerHTML: '',
      textContent: '',
      style: {},
      classList: { add() {}, remove() {} },
      insertAdjacentHTML(pos, html) {
        if (pos === 'beforebegin' && html.includes('incompat-banner')) {
          const matches = html.match(/<div class="incompat-banner"[\s\S]*?<\/div>/g) || [];
          matches.forEach(m => {
            banners.push({
              html: m,
              remove() {
                const idx = banners.indexOf(this);
                if (idx >= 0) banners.splice(idx, 1);
              },
            });
          });
        } else {
          this.innerHTML += html;
        }
      },
      scrollIntoView() {},
      addEventListener() {},
    };
  }
  return elements[id];
}

const sandbox = {
  document: {
    querySelector: () => null,
    querySelectorAll: (sel) => sel === '.incompat-banner' ? banners.slice() : [],
    getElementById: getEl,
    addEventListener() {},
  },
  window: { scrollTo() {} },
  setTimeout: () => {},
  console,
};
vm.runInNewContext(src, sandbox, { filename: 'student-eligibility.js' });

const sA = {
  scheme_id: 1, name: 'Scheme A', department: 'D1', selection_type: 'standard',
  match_status: 'passes_verified_rules', match_status_label: 'Passes verified rules',
  incompatible_with: [2], unverified_conditions: [],
};
const sB = {
  scheme_id: 2, name: 'Scheme B', department: 'D2', selection_type: 'standard',
  match_status: 'passes_verified_rules', match_status_label: 'Passes verified rules',
  incompatible_with: [1], unverified_conditions: [],
};
const payload = {
  success: true,
  match_results: [sA, sB],
  match_status_summary: {
    passes_verified_rules: 2, needs_student_information: 0,
    needs_official_verification: 0, fails_verified_rule: 0,
  },
};

// 1. Repeated renderResults() calls do not duplicate banners
sandbox.renderResults(payload);
assert.strictEqual(banners.length, 1, 'Expected 1 banner after first render');
sandbox.renderResults(payload);
assert.strictEqual(banners.length, 1, 'Expected 1 banner after repeated render (no duplicates)');

// 4. Incompatibility banner uses accessible contrast styling and role="alert"
assert(banners[0].html.includes('role="alert"'));
assert(banners[0].html.includes('#7c2d12'));
assert(banners[0].html.includes('#fffbeb'));
assert(banners[0].html.includes('#b45309'));
assert(!banners[0].html.includes('#f87171'));

// 2. Rendering 0 results removes old banners and uses updated copy
sandbox.renderResults({
  success: true,
  match_results: [],
  match_status_summary: {
    passes_verified_rules: 0, needs_student_information: 0,
    needs_official_verification: 0, fails_verified_rule: 0,
  },
});
assert.strictEqual(banners.length, 0, 'Empty result render must clear old banners');
assert(!getEl('elig-cards-stack').innerHTML.toLowerCase().includes('income bracket'));
assert(getEl('elig-cards-stack').innerHTML.includes('exact annual income'));

// 3. renderError() clears old result counts, status pills, cards, and banners
sandbox.renderResults(payload);
assert.strictEqual(banners.length, 1);
assert(getEl('elig-results-count').innerHTML.includes('elig-status-pill'));
sandbox.renderError('Server error occurred.');
assert.strictEqual(banners.length, 0, 'renderError must remove old banners');
assert(!getEl('elig-results-count').innerHTML.includes('elig-status-pill'), 'renderError must clear stale status pills');
assert(!getEl('elig-results-count').innerHTML.includes('2 scholarships'), 'renderError must clear stale count');
assert(getEl('elig-cards-stack').innerHTML.includes('role="alert"'));
assert(getEl('elig-cards-stack').innerHTML.includes('Server error occurred.'));

// 3b. resetEligibility() clears stale banners, counts, and cards
sandbox.renderResults(payload);
assert.strictEqual(banners.length, 1);
sandbox.resetEligibility();
assert.strictEqual(banners.length, 0);
assert.strictEqual(getEl('elig-cards-stack').innerHTML, '');
assert.strictEqual(getEl('elig-results-count').textContent, 'Eligibility Results');

// 5 & 6. Legacy fallback buildBadge never implies eligibility
const legacyMerit = sandbox.buildBadge('merit_based', undefined, undefined);
assert(!legacyMerit.includes('You may be eligible'));
assert(!legacyMerit.includes('You may qualify'));
assert(legacyMerit.includes('Needs official verification'));
assert(legacyMerit.includes('merit/ranking selection'));
assert(legacyMerit.includes('badge-needs-verification'));

const legacyCap = sandbox.buildBadge('cap_dependent', undefined, undefined);
assert(!legacyCap.includes('You may be eligible'));
assert(!legacyCap.includes('You may qualify'));
assert(legacyCap.includes('Needs official verification'));
assert(legacyCap.includes('CAP seat dependent'));
assert(legacyCap.includes('badge-needs-verification'));

// 7 & 8. All four statuses receive distinct card/badge classes; passes_verified_rules + cap_dependent stays green
const cases = [
  ['passes_verified_rules', 'standard', 'status-passes-verified', 'badge-passes-verified', '#22c55e'],
  ['passes_verified_rules', 'cap_dependent', 'status-passes-verified', 'badge-passes-verified', '#22c55e'],
  ['passes_verified_rules', 'merit_based', 'status-passes-verified', 'badge-passes-verified', '#22c55e'],
  ['needs_student_information', 'standard', 'status-needs-student-info', 'badge-needs-student-info', '#3b82f6'],
  ['needs_official_verification', 'standard', 'status-needs-verification', 'badge-needs-verification', '#d97706'],
  ['fails_verified_rule', 'standard', 'status-fails-verified', 'badge-fails-verified', '#dc2626'],
];
for (const [status, selType, cardCls, badgeCls, accent] of cases) {
  const html = sandbox.buildSchemeCard({
    scheme_id: 50, name: 'Test Scheme', department: 'Dept',
    selection_type: selType, match_status: status, unverified_conditions: [],
  }, {});
  assert(html.includes(`result-card ${cardCls}`), `Expected ${cardCls} for ${status}/${selType}`);
  assert(html.includes(`result-badge ${badgeCls}`), `Expected ${badgeCls} for ${status}/${selType}`);
  assert(html.includes(`border-left:4px solid ${accent}`), `Expected ${accent} for ${status}/${selType}`);
  assert(!html.includes('near-miss'), `Must not use near-miss for ${status}/${selType}`);
  assert(!html.includes('badge-near-miss'), `Must not use badge-near-miss for ${status}/${selType}`);
}

// Amber badge contrast uses WCAG AA dark amber (#92400e)
const amberBadge = sandbox.buildBadge('standard', 'needs_official_verification');
assert(amberBadge.includes('#92400e'));
assert(!amberBadge.includes('#b45309'));
"""
        proc = _run_js(script)
        self.assertEqual(
            proc.returncode,
            0,
            f"Phase 3C.3 UI regression test failed:\nSTDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}",
        )

    def test_phase_3c4_safe_official_links_and_scheme_1_guard(self):
        with open(SCHOLARSHIPS_JSON, "r", encoding="utf-8") as f:
            scholarships = json.load(f)

        s1 = next(s for s in scholarships if s["scheme_id"] == 1)
        s7 = next(s for s in scholarships if s["scheme_id"] == 7)
        s43 = next(s for s in scholarships if s["scheme_id"] == 43)

        expected_s1_url = (
            "https://mahadbt.maharashtra.gov.in/SchemeData/SchemeData"
            "?str=E9DDFA703C38E51ACE99921E698B1EE85995B38445F14746E1B0DD7E66FFF88B"
        )
        expected_s7_url = (
            "https://mahadbt.maharashtra.gov.in/SchemeData/SchemeData"
            "?str=E9DDFA703C38E51A668ED132B54E2162E54C475F826D85C79DA948301E5F7772"
        )
        self.assertEqual(s1["official_link"], expected_s1_url)
        self.assertNotIn("E5F7772", s1["official_link"])
        self.assertEqual(s7["official_link"], expected_s7_url)
        self.assertNotEqual(s1["official_link"], s7["official_link"])
        # Scheme 29 (Junior) and Scheme 39 (Senior) remain distinct
        s29 = next(s for s in scholarships if s["scheme_id"] == 29)
        s39 = next(s for s in scholarships if s["scheme_id"] == 39)
        self.assertNotEqual(s29["official_link"], s39["official_link"])
        # Scheme 41 uses corrected 64-char live sidebar URL
        s41 = next(s for s in scholarships if s["scheme_id"] == 41)
        self.assertEqual(
            s41["official_link"],
            "https://mahadbt.maharashtra.gov.in/SchemeData/SchemeData"
            "?str=E9DDFA703C38E51AA86467549C6E0CFFDFD61E992C8610ED352EC9DEF886C9CD",
        )
        self.assertNotIn("AAA8646", s41["official_link"])

        schemes_js = (ROOT / "app" / "static" / "js" / "student-schemes.js").read_text(encoding="utf-8")
        dashboard_html = (ROOT / "app" / "templates" / "student_dashboard.html").read_text(encoding="utf-8")

        # 18. Apply Guide modal and callers remain unchanged
        self.assertIn("window.showApplyComingSoon = function ()", schemes_js)
        self.assertIn("openModal('modal-apply-soon')", schemes_js)
        self.assertIn('id="modal-apply-soon"', dashboard_html)
        self.assertIn('onclick="showApplyComingSoon()"', schemes_js)
        self.assertIn('onclick="showApplyComingSoon()"', dashboard_html)

        payload = {
            "s1": {"scheme_id": 1, "official_link": s1["official_link"]},
            "s7": {"scheme_id": 7, "official_link": s7["official_link"]},
            "s43": {"scheme_id": 43, "official_link": s43["official_link"]},
            "all_schemes": [
                {"scheme_id": s["scheme_id"], "official_link": s["official_link"]}
                for s in scholarships
            ],
        }

        script = r"""
const assert = require('assert');
const fs = require('fs');
const vm = require('vm');

const src = fs.readFileSync(process.argv[1], 'utf8');
const payload = JSON.parse(fs.readFileSync(0, 'utf8'));
const elements = {};
function getEl(id) {
  if (!elements[id]) {
    elements[id] = {
      id,
      value: '',
      innerHTML: '',
      textContent: '',
      style: {},
      classList: { add() {}, remove() {} },
      insertAdjacentHTML(pos, html) { this.innerHTML += html; },
      scrollIntoView() {},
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
  URL,
  console,
};
vm.runInNewContext(src, sandbox, { filename: 'student-eligibility.js' });

const UNAVAILABLE = 'Official scheme link unavailable — check the MahaDBT portal manually.';
const GENERIC_NOTE = 'Generic portal link — search for this scheme after signing in.';

// 1 & 16. Valid direct SchemeData URL (e.g. Scheme 43)
const directHtml = sandbox.buildApplyButton(payload.s43.official_link, payload.s43.scheme_id);
assert(directHtml.includes('<a '), 'Direct link must render an anchor');
assert(directHtml.includes(`href="${payload.s43.official_link}"`));
assert(directHtml.includes('target="_blank"'));
assert(directHtml.includes('rel="noopener noreferrer"'));
assert(directHtml.includes('View Official Scheme Page'));
assert(!directHtml.includes('onclick='));
assert(!directHtml.includes('window.open'));
assert(!directHtml.includes(GENERIC_NOTE));

// 2. Valid generic login URL
const loginUrl = 'https://mahadbt.maharashtra.gov.in/login/login';
const loginHtml = sandbox.buildApplyButton(loginUrl, 23);
assert(loginHtml.includes('<a '));
assert(loginHtml.includes(`href="${loginUrl}"`));
assert(loginHtml.includes('target="_blank"'));
assert(loginHtml.includes('rel="noopener noreferrer"'));
assert(loginHtml.includes('Open MahaDBT Portal'));
assert(loginHtml.includes(GENERIC_NOTE));
assert(!loginHtml.includes('View Official Scheme Page'));
assert(!loginHtml.includes('onclick='));

// 3. Scheme 1 now uses its verified SC/Neo-Buddhist direct SchemeData URL
const s1Info = sandbox.classifyOfficialLink(payload.s1.official_link, 1);
assert.strictEqual(s1Info.kind, 'direct', 'Scheme 1 must be classified as direct');
assert.strictEqual(s1Info.url, payload.s1.official_link, 'Scheme 1 URL must match verified URL');
const s1Html = sandbox.buildApplyButton(payload.s1.official_link, 1);
assert(s1Html.includes('<a '), 'Scheme 1 must render a direct link anchor');
assert(s1Html.includes(`href="${payload.s1.official_link}"`));
assert(s1Html.includes('target="_blank"'));
assert(s1Html.includes('rel="noopener noreferrer"'));
assert(s1Html.includes('View Official Scheme Page'));
assert(!s1Html.includes(UNAVAILABLE), 'Scheme 1 must no longer show unavailable fallback');
assert(!s1Html.includes(GENERIC_NOTE));
const s1CardHtml = sandbox.buildSchemeCard({
  scheme_id: 1, name: 'GOI Post-Matric Scholarship', department: 'SJSA',
  selection_type: 'standard', match_status: 'passes_verified_rules',
  official_link: payload.s1.official_link, unverified_conditions: [],
}, {});
assert(s1CardHtml.includes('View Official Scheme Page'));
assert(!s1CardHtml.includes(UNAVAILABLE));

// 4. Scheme 7 now uses its verified ST direct SchemeData URL (formerly misdirected to Scheme 1)
const s7Info = sandbox.classifyOfficialLink(payload.s7.official_link, 7);
assert.strictEqual(s7Info.kind, 'direct', 'Scheme 7 must be classified as direct');
const s7Html = sandbox.buildApplyButton(payload.s7.official_link, 7);
assert(s7Html.includes('<a '));
assert(s7Html.includes(`href="${payload.s7.official_link}"`));
assert(s7Html.includes('target="_blank"'));
assert(s7Html.includes('rel="noopener noreferrer"'));
assert(s7Html.includes('View Official Scheme Page'));
assert(!s7Html.includes(GENERIC_NOTE));

// 5–14. Missing, null, empty, whitespace, malformed, unsafe schemes, HTTP, bad host/path, missing str
const invalidUrls = [
  undefined,
  null,
  '',
  '   ',
  'not a url',
  '/SchemeData/SchemeData?str=ABC',
  'javascript:alert(1)',
  'data:text/html,<script>alert(1)</script>',
  'vbscript:msgbox(1)',
  'file:///etc/passwd',
  'http://mahadbt.maharashtra.gov.in/login/login',
  'http://mahadbt.maharashtra.gov.in/SchemeData/SchemeData?str=ABC',
  'https://evil.example.com/SchemeData/SchemeData?str=ABC',
  'https://mahadbt.maharashtra.gov.in.evil.com/login/login',
  'https://user:pass@mahadbt.maharashtra.gov.in/login/login',
  'https://mahadbt.maharashtra.gov.in:8443/login/login',
  'https://mahadbt.maharashtra.gov.in/',
  'https://mahadbt.maharashtra.gov.in/other/path',
  'https://mahadbt.maharashtra.gov.in/SchemeData/SchemeData',
  'https://mahadbt.maharashtra.gov.in/SchemeData/SchemeData?str=',
  'https://mahadbt.maharashtra.gov.in/SchemeData/SchemeData?str=%20%20',
  // Strict 64-hex token, extra query parameter, and fragment rejections
  `https://mahadbt.maharashtra.gov.in/SchemeData/SchemeData?str=${'A'.repeat(63)}`,
  `https://mahadbt.maharashtra.gov.in/SchemeData/SchemeData?str=${'A'.repeat(65)}`,
  `https://mahadbt.maharashtra.gov.in/SchemeData/SchemeData?str=${'A'.repeat(63)}G`,
  `https://mahadbt.maharashtra.gov.in/SchemeData/SchemeData?str=${'A'.repeat(64)}&extra=1`,
  `https://mahadbt.maharashtra.gov.in/SchemeData/SchemeData?str=${'A'.repeat(64)}&str=${'B'.repeat(64)}`,
  `https://mahadbt.maharashtra.gov.in/SchemeData/SchemeData?str=${'A'.repeat(64)}#section`,
  `https://mahadbt.maharashtra.gov.in/SchemeData/SchemeData?str=${'A'.repeat(64)}#`,
  'https://mahadbt.maharashtra.gov.in/login/login?next=/dashboard',
  'https://mahadbt.maharashtra.gov.in/login/login?',
  'https://mahadbt.maharashtra.gov.in/login/login#top',
  'https://mahadbt.maharashtra.gov.in/login/login#',
];
for (const bad of invalidUrls) {
  const html = sandbox.buildApplyButton(bad, 43);
  assert(!html.includes('<a '), `Must reject invalid/unsafe URL: ${String(bad)}`);
  assert(!html.includes('href='), `Must not emit href for: ${String(bad)}`);
  assert(html.includes(UNAVAILABLE), `Must show fallback for: ${String(bad)}`);
}

// 15. Attribute / HTML injection attempts are rejected
const injUrl = 'https://mahadbt.maharashtra.gov.in/SchemeData/SchemeData?str=ABC" onclick="alert(1)"><script>x</script>';
const injHtml = sandbox.buildApplyButton(injUrl, 43);
assert(!injHtml.includes('<a '), 'Injection in str parameter must be rejected');
assert(!injHtml.includes('onclick='), 'Must neutralize attribute breakout onclick=');
assert(!injHtml.includes('<script>'), 'Must neutralize injected script tag');
assert(injHtml.includes(UNAVAILABLE));

const injLoginUrl = 'https://mahadbt.maharashtra.gov.in/login/login?next=" onclick="alert(1)"><script>x</script>';
const injLoginHtml = sandbox.buildApplyButton(injLoginUrl, 23);
assert(!injLoginHtml.includes('<a '), 'Login URL with query injection must be rejected');
assert(!injLoginHtml.includes('onclick='), 'Must reject attribute breakout on login URL');
assert(!injLoginHtml.includes('<script>'), 'Must reject script tag on login URL');
assert(injLoginHtml.includes(UNAVAILABLE));

// 16b. Verify all 45 real dataset records classify as expected (45 direct, 0 login, 0 unavailable)
const directIds = [];
const loginIds = [];
const blockedIds = [];
for (const s of payload.all_schemes) {
  const info = sandbox.classifyOfficialLink(s.official_link, s.scheme_id);
  if (info.kind === 'direct') directIds.push(s.scheme_id);
  else if (info.kind === 'login') loginIds.push(s.scheme_id);
  else blockedIds.push(s.scheme_id);
}
assert.deepStrictEqual(blockedIds, [], 'No scheme should be unavailable/blocked in current dataset');
assert.deepStrictEqual(loginIds, [], 'No generic login links should remain in current dataset');
assert.deepStrictEqual(
  directIds.sort((a, b) => a - b),
  Array.from({ length: 45 }, (_, i) => i + 1),
  'All 45 schemes must classify as direct official SchemeData URLs'
);
assert.strictEqual(
  new Set(payload.all_schemes.map(s => s.official_link)).size,
  45,
  'All 45 direct URLs must be unique'
);

// 17. All four eligibility status groups render link actions inside .result-actions without claiming eligibility
for (const status of [
  'passes_verified_rules',
  'needs_student_information',
  'needs_official_verification',
  'fails_verified_rule',
]) {
  const card = sandbox.buildSchemeCard({
    scheme_id: 43, name: 'Minority DTE', department: 'DTE',
    selection_type: 'standard', match_status: status,
    official_link: payload.s43.official_link, unverified_conditions: [],
  }, {});
  assert(card.includes('class="result-actions"'));
  assert(card.includes('View Official Scheme Page'));
  assert(card.includes('rel="noopener noreferrer"'));
  assert(!card.includes('You are eligible'));
}
"""
        proc = _run_js(script, payload)
        self.assertEqual(
            proc.returncode,
            0,
            f"Phase 3C.4 safe official link test failed:\nSTDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}",
        )

    def test_phase_4a1_sc_label_clarification_preserves_sc_value_and_matching(self):
        dashboard_html = (ROOT / "app" / "templates" / "student_dashboard.html").read_text(encoding="utf-8")
        self.assertIn(
            '<option value="SC">SC (Neo-Buddhist inclusion depends on scheme rules)</option>',
            dashboard_html,
        )
        self.assertNotIn('<option value="Neo-Buddhist">', dashboard_html)

        with open(SCHOLARSHIPS_JSON, "r", encoding="utf-8") as f:
            scholarships = json.load(f)

        targets = [s for s in scholarships if s["scheme_id"] in (1, 2, 3, 4, 6)]
        self.assertEqual(sorted(s["scheme_id"] for s in targets), [1, 2, 3, 4, 6])

        results = evaluate_eligibility_statuses(
            {
                "domicile": "Maharashtra",
                "caste": "SC",
                "religion": "Buddhist",
                "gender": "Male",
                "income": 150000,
                "ssc_status": "Pass",
                "course_code": "UG-BE-BTech",
                "course_level": "UG",
                "course_type": "Professional",
                "course_types": ["Professional", "Technical"],
                "stream": "Engineering",
                "admission_type": "CAP",
                "applicant_type": "Hosteller",
                "current_class": "11th",
                "ssc_percentage": 80,
            },
            targets,
        )
        by_id = {r["scheme_id"]: r for r in results}
        for sid in (1, 2, 3, 4, 6):
            with self.subTest(scheme_id=sid):
                self.assertNotIn("caste_categories", by_id[sid]["failed_verified_rules"])
                self.assertNotIn("caste", by_id[sid]["missing_student_info"])


if __name__ == "__main__":
    unittest.main()
