"""Contract test verifying student-eligibility.js honors Phase 0 match statuses."""
from pathlib import Path
import shutil
import subprocess
import unittest

ROOT = Path(__file__).resolve().parent.parent
JS_FILE = ROOT / "app" / "static" / "js" / "student-eligibility.js"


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
assert(unverifiedCard.includes('result-card near-miss'));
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
assert(passedCard.includes('result-card eligible'));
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
        proc = subprocess.run(
            ["node", "-e", script, str(JS_FILE)],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(
            proc.returncode,
            0,
            f"JS contract test failed:\nSTDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}",
        )


if __name__ == "__main__":
    unittest.main()
