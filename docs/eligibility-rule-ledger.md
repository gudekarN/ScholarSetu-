# ScholarSetu — Eligibility Rule Ledger (Phase 0)

**Date:** 2026-12-26  
**Phase:** Phase 0 — Evidence Ledger and Safe Match Status  
**Source basis:** [docs/scholarship-eligibility-audit.md](./scholarship-eligibility-audit.md) and `app/static/data/scholarships.json`  
**Scope:** **MahaDBT 1.0 only.** No MahaDBT 2.0 criteria are used. No eligibility conditions are invented.

> **Phase 0 Safety Rule:** Unverified conditions (GR inaccessible, unreadable, scanned, garbled, pending bilingual review, or not implemented in the matcher) must **never** act as active eligibility filters or cause `fails_verified_rule`.

## 1. Canonical Eligibility Outcomes (Phase 0)

| Code | Label | Trigger Condition | Safety Invariant |
|---|---|---|---|
| `fails_verified_rule` | Fails a verified rule | At least one active, verified rule fails using a present student input | Never triggered by unverified conditions or missing inputs |
| `passes_verified_rules` | Passes verified rules | All active, verified rules pass with present inputs and no unverified conditions apply | Not a guarantee of final award, merit selection, or CAP seat allocation |
| `needs_student_information` | Needs student information | No verified rule failed, and one or more required inputs for verified rules are missing (`None` or blank) | Missing data must not silently pass or silently fail a student |
| `needs_official_verification` | Needs official verification | No verified rule failed and no verified-rule input is missing, but the scheme has unverified conditions, unreadable/inaccessible GR evidence, or unchecked JSON rule keys | Unverified rules are reported for verification and never enforced as exclusions |

## 2. Evidence Status Definitions

| Evidence Status | Meaning |
|---|---|
| `High` | MahaDBT 1.0 detail page and readable linked GR corroborate material criteria cited in the audit. Note: unchecked JSON/GR conditions still remain unimplemented in Phase 0. |
| `Medium` | MahaDBT 1.0 detail page was readable, but the linked GR was inaccessible, unreadable, non-extractable, or requires bilingual Marathi review. Affected rules stay `needs_official_verification`. |
| `Needs verification` | Important conditions, boundaries, or linked GR sources could not be independently verified from accessible official evidence. Must not be used as active filters. |

## 3. Stored `official_link` Audit Summary

- **Direct & correct MahaDBT 1.0 URLs (5):** records 2, 12, 16, 21, 42
- **Misdirected URLs (2):**
  - Record **1** (Government Of India Post-Matric Scholarship): stored `https://mahadbt.maharashtra.gov.in/SchemeData/SchemeData?str=E9DDFA703C38E51A668ED132B54E2162E54C475F826D85C79DA948301E5F7772` → audit 1.0 detail URL `https://mahadbt.maharashtra.gov.in/SchemeData/SchemeData?str=E9DDFA703C38E51ACE99921E698B1EE85995B38445F14746E1B0DD7E66FFF88B`
  - Record **43** (Scholarship for students of minority communities pursuing Higher and Professional courses (DTE)): stored `https://mahadbt.maharashtra.gov.in/SchemeData/SchemeData?str=E9DDFA703C38E51A3DED9E25855FB26766A86AA048E5C167661433728284252E` → audit 1.0 detail URL `https://mahadbt.maharashtra.gov.in/SchemeData/SchemeData?str=E9DDFA703C38E51A2C489D8FEE1DE79D3D179EC97AB141825125A9561892EF10`
- **Generic login URL (`https://mahadbt.maharashtra.gov.in/login/login`) (38):** records 3, 4, 5, 6, 7, 8, 9, 10, 11, 13, 14, 15, 17, 18, 19, 20, 22, 23, 24, 25, 26, 27, 28, 29, 30, 31, 32, 33, 34, 35, 36, 37, 38, 39, 40, 41, 44, 45

## 4. Scheme-by-Scheme Evidence Ledger (All 45 MahaDBT 1.0 Schemes)

Active matcher checks listed below reflect the **existing** helper in `app/utils/__init__.py` without altering income, course, admission, gap, or disability matching logic in Phase 0. Any field flagged as unverified via scheme metadata (`unverified_conditions` / `rule_evidence`) is skipped as an active filter and reported under `needs_official_verification`.

### 1. Government Of India Post-Matric Scholarship

- **Department:** Social Justice and Special Assistance Department | **Selection type:** `standard`
- **MahaDBT 1.0 Detail Page:** [https://mahadbt.maharashtra.gov.in/SchemeData/SchemeData?str=E9DDFA703C38E51ACE99921E698B1EE85995B38445F14746E1B0DD7E66FFF88B](https://mahadbt.maharashtra.gov.in/SchemeData/SchemeData?str=E9DDFA703C38E51ACE99921E698B1EE85995B38445F14746E1B0DD7E66FFF88B)
- **Linked GR PDF:** [1.pdf](https://mahadbt.maharashtra.gov.in/PDF/1.pdf)
- **Stored `official_link` status:** `WRONG_LINK (see Section 3)`
- **Audit Evidence Status:** **High** — High for readable GR criteria; confirm exact course-group handling before implementation
- **JSON fields currently checked by matcher:** `admission_types`, `applicant_types`, `caste_categories`, `course_levels`, `course_types`, `disability_required`, `domicile`, `income_criteria`
- **Unchecked eligibility keys in JSON (never enforced in Phase 0):** `additional_conditions`, `minimum_education`
- **Phase 0 Outcome Ceiling (when no verified rule fails):** `needs_official_verification` (unchecked JSON conditions and/or GR review remain unresolved)
- **Audit Findings & Source Gaps:** Official criteria include SC or Neo-Buddhist status, Maharashtra residence, parent/guardian income up to ₹2.5 lakh, and post-matric study. The linked 2023 GR also specifies course/stage, prior qualification, attendance, failure, concurrent-award, and admission restrictions. JSON omits School from course levels, although post-matric classes include XI/XII; several GR conditions are prose or absent from the helper. The stored official_link is wrong: it opens the ST GOI scheme (record 7). **Correction:** point the record to the SC detail URL above, model verified course and GR conditions explicitly, and ask for required stage/exam, attendance, prior award, and admission facts. **Confidence: High** for readable GR criteria; confirm exact course-group handling before implementation.

### 2. Post-Matric Tuition Fee and Examination Fee (Freeship)

- **Department:** Social Justice and Special Assistance Department | **Selection type:** `standard`
- **MahaDBT 1.0 Detail Page:** [https://mahadbt.maharashtra.gov.in/SchemeData/SchemeData?str=E9DDFA703C38E51AE0CB048159E784170A4F3BD768B3A64E4772B0EF7B9990B2](https://mahadbt.maharashtra.gov.in/SchemeData/SchemeData?str=E9DDFA703C38E51AE0CB048159E784170A4F3BD768B3A64E4772B0EF7B9990B2)
- **Linked GR PDF:** [2.pdf](https://mahadbt.maharashtra.gov.in/PDF/2.pdf)
- **Stored `official_link` status:** `DIRECT_OK`
- **Audit Evidence Status:** **Medium** — Medium; the PDF is text-extractable, but Marathi admission wording needs review
- **JSON fields currently checked by matcher:** `admission_types`, `applicant_types`, `caste_categories`, `course_levels`, `course_types`, `disability_required`, `domicile`, `income_criteria`
- **Unchecked eligibility keys in JSON (never enforced in Phase 0):** `additional_conditions`, `minimum_education`
- **Phase 0 Outcome Ceiling (when no verified rule fails):** `needs_official_verification` (unchecked JSON conditions and/or GR review remain unresolved)
- **Audit Findings & Source Gaps:** The detail page says SC/Neo-Buddhist, Maharashtra residence, parent/guardian income above ₹2.5 lakh, post-matric course, and CAP admission for professional courses. The record stores a minimum of ₹2.5 lakh; inclusive helper comparison admits exactly ₹2.5 lakh, contrary to “above.” Its course levels omit School. The linked 2025 corrigendum describes an institute-level admission pathway for authorized professional-course seats after CAP rounds; the detail page’s CAP wording is narrower, so use the applicable GR/1.0 interpretation instead of assuming every institute-level admission qualifies. The helper ignores one-failure/course-progression rules. **Correction:** represent strict income bounds, exact admission pathway, and course/renewal rules. **Confidence: Medium**; the PDF is text-extractable, but Marathi admission wording needs review.

### 3. Maintenance Allowance for student Studying in professional courses

- **Department:** Social Justice and Special Assistance Department | **Selection type:** `standard`
- **MahaDBT 1.0 Detail Page:** [https://mahadbt.maharashtra.gov.in/SchemeData/SchemeData?str=E9DDFA703C38E51A178A7905AEC2C82CFA6A7ADA9024B0C242EEB3AA7065D22A](https://mahadbt.maharashtra.gov.in/SchemeData/SchemeData?str=E9DDFA703C38E51A178A7905AEC2C82CFA6A7ADA9024B0C242EEB3AA7065D22A)
- **Linked GR PDF:** [3.pdf](https://mahadbt.maharashtra.gov.in/PDF/3.pdf)
- **Stored `official_link` status:** `GENERIC_LOGIN`
- **Audit Evidence Status:** **Needs verification** — Needs verification for GR-specific details; page-level criteria are readable
- **JSON fields currently checked by matcher:** `admission_types`, `applicant_types`, `caste_categories`, `course_levels`, `course_types`, `disability_required`, `domicile`, `income_criteria`
- **Unchecked eligibility keys in JSON (never enforced in Phase 0):** `additional_conditions`
- **Unchecked top-level metadata:** `dependent_on=[1]`
- **Phase 0 Outcome Ceiling (when no verified rule fails):** `needs_official_verification` (unchecked JSON conditions and/or GR review remain unresolved)
- **Audit Findings & Source Gaps:** The page requires an SC professional-course student who is a GOI Post-Matric Scholarship beneficiary, within the stated income limit, and living in a qualifying hostel. JSON records a dependency on scheme 1 and repeats conditions, but dependent_on is not enforced. The form cannot distinguish government, institute-attached, or outside hostel. The GR extraction returned only one line, so its full conditions were not independently verified. **Correction:** enforce the GOI-beneficiary prerequisite and hostel category, and resolve the GR before encoding additional rules. **Confidence: Needs verification** for GR-specific details; page-level criteria are readable.

### 4. Rajarshri Chhatrapati Shahu Maharaj Merit Scholarship

- **Department:** Social Justice and Special Assistance Department | **Selection type:** `standard`
- **MahaDBT 1.0 Detail Page:** [https://mahadbt.maharashtra.gov.in/SchemeData/SchemeData?str=E9DDFA703C38E51ADF0B5B3136AAAD4C06BEFD7079D45EBAADC7F5BA9DCAA1F3](https://mahadbt.maharashtra.gov.in/SchemeData/SchemeData?str=E9DDFA703C38E51ADF0B5B3136AAAD4C06BEFD7079D45EBAADC7F5BA9DCAA1F3)
- **Linked GR PDF:** [4.pdf](https://mahadbt.maharashtra.gov.in/PDF/4.pdf)
- **Stored `official_link` status:** `GENERIC_LOGIN`
- **Audit Evidence Status:** **High** — High (page and linked GR readable)
- **JSON fields currently checked by matcher:** `admission_types`, `applicant_types`, `caste_categories`, `course_levels`, `disability_required`, `domicile`, `income_criteria`, `min_previous_percentage`
- **Unchecked eligibility keys in JSON (never enforced in Phase 0):** `class_levels`, `previous_exam`
- **Phase 0 Outcome Ceiling (when no verified rule fails):** `needs_official_verification` (unchecked JSON conditions and/or GR review remain unresolved)
- **Audit Findings & Source Gaps:** The page says SC students in class 11 or 12, Maharashtra resident, with at least 75% in SSC; there is no income ceiling. JSON has School, classes 11th/12th, 75%, and SSC, but the helper checks only a generic percentage and ignores class_levels and previous_exam. The form’s year is ignored and its percentage prompt says previous year, not SSC. The stored link is generic login. **Correction:** capture current class and SSC percentage as separate facts and enforce class/year. **Confidence: High** (page and linked GR readable).

### 5. Post-Matric Scholarship for persons with disability

- **Department:** Social Justice and Special Assistance Department | **Selection type:** `standard`
- **MahaDBT 1.0 Detail Page:** [https://mahadbt.maharashtra.gov.in/SchemeData/SchemeData?str=E9DDFA703C38E51ABCC44582035F06CB9B6B2704869FE16E9E8F561A36261D4D](https://mahadbt.maharashtra.gov.in/SchemeData/SchemeData?str=E9DDFA703C38E51ABCC44582035F06CB9B6B2704869FE16E9E8F561A36261D4D)
- **Linked GR PDF:** [5.pdf](https://mahadbt.maharashtra.gov.in/PDF/5.pdf)
- **Stored `official_link` status:** `GENERIC_LOGIN`
- **Audit Evidence Status:** **Medium** — Medium on page criteria; Needs verification on PDF-only details
- **JSON fields currently checked by matcher:** `admission_types`, `applicant_types`, `course_levels`, `course_types`, `disability_required`, `domicile`, `income_criteria`, `minimum_disability_percentage`
- **Unchecked eligibility keys in JSON (never enforced in Phase 0):** `additional_conditions`
- **Unchecked top-level metadata:** `incompatible_with=['ALL']`, `failure_rules`
- **Phase 0 Outcome Ceiling (when no verified rule fails):** `needs_official_verification` (unchecked JSON conditions and/or GR review remain unresolved)
- **Audit Findings & Source Gaps:** The page states minimum 40% disability, Maharashtra domicile, and study in a recognized institution. The record stores the 40% threshold, but a blank form percentage is converted to 40, allowing an unconfirmed threshold match. JSON also contains course completion, repeat-level, employment, distance-study, and medical-PG conditions; failure rules are group-specific. None are enforced. The form does not ask these facts. JSON starts at UG although post-matric may include XI/XII; confirm covered classes from the GR rather than assume. The GR PDF was not text-readable. **Correction:** require an entered/certified disability percentage and add group/course, institution, study-mode, repeat, and completion facts after GR verification. **Confidence: Medium** on page criteria; **Needs verification** on PDF-only details.

### 6. Vocational Training Fee reimbursement for the students belonging to Scheduled Caste category Students

- **Department:** Social Justice and Special Assistance Department | **Selection type:** `cap_dependent`
- **MahaDBT 1.0 Detail Page:** [https://mahadbt.maharashtra.gov.in/SchemeData/SchemeData?str=E9DDFA703C38E51A018CC49F7EDF7669263658A643602B20E9A001B39A682B16](https://mahadbt.maharashtra.gov.in/SchemeData/SchemeData?str=E9DDFA703C38E51A018CC49F7EDF7669263658A643602B20E9A001B39A682B16)
- **Linked GR PDF:** [81.pdf](https://mahadbt.maharashtra.gov.in/PDF/81.pdf)
- **Stored `official_link` status:** `GENERIC_LOGIN`
- **Audit Evidence Status:** **High** — High (GR text extractable)
- **JSON fields currently checked by matcher:** `admission_types`, `applicant_types`, `caste_categories`, `course_levels`, `course_types`, `disability_required`, `domicile`, `income_slabs`
- **Unchecked eligibility keys in JSON (never enforced in Phase 0):** `additional_conditions`, `minimum_education`
- **Unchecked top-level metadata:** `renewal_policy`, `seat_quota`
- **Phase 0 Outcome Ceiling (when no verified rule fails):** `needs_official_verification` (unchecked JSON conditions and/or GR review remain unresolved)
- **Audit Findings & Source Gaps:** The official page/GR describes PPP and centralized-admission vocational training reimbursement, approved course/provider, no management quota, attendance/progress requirements, and distinct treatment by SSC status and income. JSON has three income slabs, but the matcher only rejects incomes above ₹8 lakh; it does not test slab conditions or SSC pass/fail. The ₹2.5-lakh endpoint overlaps the first and second slabs, while the source distinguishes an above-₹2.5-lakh band. The form cannot represent SSC result, PPP, provider approval, or prior training benefit. **Correction:** make mutually exclusive, boundary-explicit income branches; request SSC and training/admission/provider facts; enforce attendance, exams, and duplicate-benefit rules. **Confidence: High** (GR text extractable).

### 7. Post Matric Scholarship Scheme (Government Of India)

- **Department:** Tribal Development Department | **Selection type:** `standard`
- **MahaDBT 1.0 Detail Page:** [https://mahadbt.maharashtra.gov.in/SchemeData/SchemeData?str=E9DDFA703C38E51A668ED132B54E2162E54C475F826D85C79DA948301E5F7772](https://mahadbt.maharashtra.gov.in/SchemeData/SchemeData?str=E9DDFA703C38E51A668ED132B54E2162E54C475F826D85C79DA948301E5F7772)
- **Linked GR PDF:** [6.pdf](https://mahadbt.maharashtra.gov.in/PDF/6.pdf)
- **Stored `official_link` status:** `GENERIC_LOGIN`
- **Audit Evidence Status:** **Medium** — Medium on page criteria; Needs verification on GR additions
- **JSON fields currently checked by matcher:** `admission_types`, `applicant_types`, `caste_categories`, `course_levels`, `course_types`, `disability_required`, `domicile`, `income_criteria`
- **Unchecked eligibility keys in JSON (never enforced in Phase 0):** `additional_conditions`, `minimum_education`
- **Unchecked top-level metadata:** `renewal_policy`
- **Phase 0 Outcome Ceiling (when no verified rule fails):** `needs_official_verification` (unchecked JSON conditions and/or GR review remain unresolved)
- **Audit Findings & Source Gaps:** The page states ST status, family income up to ₹2.5 lakh, minimum 10th pass, and drop/renewal conditions. JSON records these in basic fields or text, but the helper does not evaluate minimum education, two consecutive drops, previous-year pass, or renewal. Its course levels omit School. The GR returned no extractable text, so additional course/institution and benefit details remain unverified. **Correction:** enforce verified education/drop/renewal criteria and confirm eligible course groups from GR. **Confidence: Medium** on page criteria; **Needs verification** on GR additions.

### 8. Tuition Fee & Exam Fee for Tribal Students (Freeship)

- **Department:** Tribal Development Department | **Selection type:** `standard`
- **MahaDBT 1.0 Detail Page:** [https://mahadbt.maharashtra.gov.in/SchemeData/SchemeData?str=E9DDFA703C38E51AE7C10C1B9446574716EB93196C4CB29808753F77C61BEF29](https://mahadbt.maharashtra.gov.in/SchemeData/SchemeData?str=E9DDFA703C38E51AE7C10C1B9446574716EB93196C4CB29808753F77C61BEF29)
- **Linked GR PDF:** [7.pdf](https://mahadbt.maharashtra.gov.in/PDF/7.pdf)
- **Stored `official_link` status:** `GENERIC_LOGIN`
- **Audit Evidence Status:** **Medium** — Medium for page-level threshold; Needs verification for GR-only criteria
- **JSON fields currently checked by matcher:** `admission_types`, `applicant_types`, `caste_categories`, `course_levels`, `course_types`, `disability_required`, `domicile`, `income_criteria`
- **Unchecked eligibility keys in JSON (never enforced in Phase 0):** `additional_conditions`
- **Unchecked top-level metadata:** `renewal_policy`
- **Phase 0 Outcome Ceiling (when no verified rule fails):** `needs_official_verification` (unchecked JSON conditions and/or GR review remain unresolved)
- **Audit Findings & Source Gaps:** The detail page describes ST students above the ₹2.5-lakh income threshold and renewal tied to passing the previous year. JSON uses an inclusive minimum of ₹2.5 lakh, so the boundary is wrong if “above” is strict; coarse income brackets can move applicants across the threshold. The helper does not enforce pass/renewal rules. The linked GR was not text-readable, so precise course/institution scope needs confirmation. **Correction:** encode strict boundary semantics and renewal status only after checking the GR. **Confidence: Medium** for page-level threshold; **Needs verification** for GR-only criteria.

### 9. Vocational Education Fee Reimbursement

- **Department:** Tribal Development Department | **Selection type:** `standard`
- **MahaDBT 1.0 Detail Page:** [https://mahadbt.maharashtra.gov.in/SchemeData/SchemeData?str=E9DDFA703C38E51A903EC510F2DCBF009D17A0AB763F0C2343B13AF0AB323366](https://mahadbt.maharashtra.gov.in/SchemeData/SchemeData?str=E9DDFA703C38E51A903EC510F2DCBF009D17A0AB763F0C2343B13AF0AB323366)
- **Linked GR PDF:** [8.pdf](https://mahadbt.maharashtra.gov.in/PDF/8.pdf)
- **Stored `official_link` status:** `GENERIC_LOGIN`
- **Audit Evidence Status:** **Medium** — Medium for page evidence; Needs verification for full GR course scope
- **JSON fields currently checked by matcher:** `admission_types`, `applicant_types`, `caste_categories`, `course_levels`, `course_types`, `disability_required`, `domicile`, `income_criteria`
- **Unchecked eligibility keys in JSON (never enforced in Phase 0):** `additional_conditions`
- **Unchecked top-level metadata:** `renewal_policy`
- **Phase 0 Outcome Ceiling (when no verified rule fails):** `needs_official_verification` (unchecked JSON conditions and/or GR review remain unresolved)
- **Audit Findings & Source Gaps:** The page describes ST vocational/professional course reimbursement, an income threshold above ₹2.5 lakh, and benefit pathways distinguishing SSC pass/fail; benefit text caps the higher-income route at ₹8 lakh. JSON has only a ₹2.5-lakh minimum and no maximum or SSC branch. The helper can match above ₹8 lakh and cannot select the correct pathway. Renewal/pass rules in JSON are ignored. **Correction:** use strict lower and explicit upper boundaries, collect SSC status and exact approved course, and enforce renewal. The linked GR had no extractable text. **Confidence: Medium** for page evidence; **Needs verification** for full GR course scope.

### 10. Vocational Education Maintenance Allowance

- **Department:** Tribal Development Department | **Selection type:** `standard`
- **MahaDBT 1.0 Detail Page:** [https://mahadbt.maharashtra.gov.in/SchemeData/SchemeData?str=E9DDFA703C38E51A150D8D3BD5BBF9E579F0BA8D2D926043D82C17776CB73469](https://mahadbt.maharashtra.gov.in/SchemeData/SchemeData?str=E9DDFA703C38E51A150D8D3BD5BBF9E579F0BA8D2D926043D82C17776CB73469)
- **Linked GR PDF:** [9.pdf](https://mahadbt.maharashtra.gov.in/PDF/9.pdf)
- **Stored `official_link` status:** `GENERIC_LOGIN`
- **Audit Evidence Status:** **Medium** — Medium for page criteria; Needs verification for GR details
- **JSON fields currently checked by matcher:** `admission_types`, `applicant_types`, `caste_categories`, `course_levels`, `course_types`, `disability_required`, `domicile`, `income_criteria`
- **Unchecked eligibility keys in JSON (never enforced in Phase 0):** `additional_conditions`
- **Unchecked top-level metadata:** `renewal_policy`, `income_logic`
- **Phase 0 Outcome Ceiling (when no verified rule fails):** `needs_official_verification` (unchecked JSON conditions and/or GR review remain unresolved)
- **Audit Findings & Source Gaps:** The page distinguishes maintenance allowance at/below ₹2.5 lakh from freeship treatment above that threshold, and requires passing/renewal for continued benefits. JSON has a maximum of ₹2.5 lakh plus an income-logic slab beginning at ₹2.5 lakh, creating overlap at the boundary. The helper ignores the slab and renewal rules, so it cannot distinguish the award pathway. **Correction:** make the two income bands mutually exclusive using official inclusivity wording and add previous-year outcome. The linked GR had no extractable text. **Confidence: Medium** for page criteria; **Needs verification** for GR details.

### 11. Vocational Training Fee reimbursement for the students belonging to Scheduled Tribe Category

- **Department:** Tribal Development Department | **Selection type:** `cap_dependent`
- **MahaDBT 1.0 Detail Page:** [https://mahadbt.maharashtra.gov.in/SchemeData/SchemeData?str=E9DDFA703C38E51A1CE86EBA1BA63DA13D68304CE1D46C55A5B53B49580C2589](https://mahadbt.maharashtra.gov.in/SchemeData/SchemeData?str=E9DDFA703C38E51A1CE86EBA1BA63DA13D68304CE1D46C55A5B53B49580C2589)
- **Linked GR PDF:** [82.pdf](https://mahadbt.maharashtra.gov.in/PDF/82.pdf)
- **Stored `official_link` status:** `GENERIC_LOGIN`
- **Audit Evidence Status:** **High** — High (linked GR text extractable)
- **JSON fields currently checked by matcher:** `admission_types`, `applicant_types`, `caste_categories`, `course_levels`, `course_types`, `disability_required`, `domicile`, `income_slabs`
- **Unchecked eligibility keys in JSON (never enforced in Phase 0):** `additional_conditions`, `family_constraints`, `income_definition`, `minimum_education`
- **Unchecked top-level metadata:** `renewal_policy`, `seat_quota`
- **Phase 0 Outcome Ceiling (when no verified rule fails):** `needs_official_verification` (unchecked JSON conditions and/or GR review remain unresolved)
- **Audit Findings & Source Gaps:** Official criteria include ST status, PPP/central admission, approved training, no management quota, family-income/SSC-dependent benefits, and attendance/progress conditions. JSON has a two-child limit and income slabs, but the helper evaluates neither, nor SSC status, PPP, course approval, prior training benefits, or attendance. The ₹2.5-lakh endpoint overlaps. **Correction:** use explicit conditional pathways and collect family count, SSC result, training route/provider, prior benefits, attendance, and exam progress. **Confidence: High** (linked GR text extractable).

### 12. Post Matric Scholarship to VJNT Students

- **Department:** OBC, SEBC, VJNT & SBC Welfare Department | **Selection type:** `standard`
- **MahaDBT 1.0 Detail Page:** [https://mahadbt.maharashtra.gov.in/SchemeData/SchemeData?str=E9DDFA703C38E51AFD83FFC8C5199983E26D3BE9645241F26E1947ED73B2823D](https://mahadbt.maharashtra.gov.in/SchemeData/SchemeData?str=E9DDFA703C38E51AFD83FFC8C5199983E26D3BE9645241F26E1947ED73B2823D)
- **Linked GR PDF:** [29.pdf](https://mahadbt.maharashtra.gov.in/PDF/29.pdf)
- **Stored `official_link` status:** `DIRECT_OK`
- **Audit Evidence Status:** **Medium** — Medium on the page; Needs verification for inaccessible GR
- **JSON fields currently checked by matcher:** `admission_types`, `applicant_types`, `caste_categories`, `course_levels`, `course_types`, `disability_required`, `domicile`, `income_criteria`
- **Unchecked eligibility keys in JSON (never enforced in Phase 0):** `additional_conditions`, `family_constraints`
- **Unchecked top-level metadata:** `incompatible_with=['ALL']`, `failure_rules`, `renewal_policy`
- **Phase 0 Outcome Ceiling (when no verified rule fails):** `needs_official_verification` (unchecked JSON conditions and/or GR review remain unresolved)
- **Audit Findings & Source Gaps:** The page describes VJNT, Maharashtra residence, parent/guardian income up to ₹2.5 lakh, approved post-matric course, professional CAP admission, attendance, family-child limit, no simultaneous award, and progression/failure conditions. JSON stores several as text but the helper ignores them; School is absent from levels. The linked GR was inaccessible. **Correction:** enforce only after representing course/attendance/progression, family, other-award and admission facts; confirm details against the GR. **Confidence: Medium** on the page; **Needs verification** for inaccessible GR.

### 13. Tuition Fees and Examination Fees to VJNT Students

- **Department:** OBC, SEBC, VJNT & SBC Welfare Department | **Selection type:** `standard`
- **MahaDBT 1.0 Detail Page:** [https://mahadbt.maharashtra.gov.in/SchemeData/SchemeData?str=E9DDFA703C38E51AAC3D52BF09BB773555F3C82D946AC992C39B99CA73982F62](https://mahadbt.maharashtra.gov.in/SchemeData/SchemeData?str=E9DDFA703C38E51AAC3D52BF09BB773555F3C82D946AC992C39B99CA73982F62)
- **Linked GR PDF:** [30.pdf](https://mahadbt.maharashtra.gov.in/PDF/30.pdf)
- **Stored `official_link` status:** `GENERIC_LOGIN`
- **Audit Evidence Status:** **Needs verification** — Needs verification for the GR-derived boundary and full scope
- **JSON fields currently checked by matcher:** `admission_types`, `applicant_types`, `caste_categories`, `course_levels`, `course_types`, `disability_required`, `domicile`, `income_criteria`
- **Unchecked eligibility keys in JSON (never enforced in Phase 0):** `additional_conditions`
- **Unchecked top-level metadata:** `failure_rules`, `renewal_policy`, `course_constraints`
- **Phase 0 Outcome Ceiling (when no verified rule fails):** `needs_official_verification` (unchecked JSON conditions and/or GR review remain unresolved)
- **Audit Findings & Source Gaps:** The page lists government-approved post-matric course/institution conditions, professional and health-course admission routes, agricultural quota conditions, and course/institution exclusions. JSON broadly allows professional/technical courses and has an ₹8-lakh ceiling, but exact income and course branches were not independently established from the inaccessible GR. CAP is checked only through a broad admission field and institution/course details are ignored. **Correction:** verify income and enumerated course/admission/institution scope from an accessible GR copy, then capture exact course and route. **Confidence: Needs verification** for the GR-derived boundary and full scope.

### 14. Payment of Maintenance Allowance to VJNT and SBC Students Studying in Professional Courses and Living in Hostel Attached to Professional Colleges

- **Department:** OBC, SEBC, VJNT & SBC Welfare Department | **Selection type:** `standard`
- **MahaDBT 1.0 Detail Page:** [https://mahadbt.maharashtra.gov.in/SchemeData/SchemeData?str=E9DDFA703C38E51ADF6AE1F1FBCD6E5590683EDAFF0DF60958CB2C07261F364B](https://mahadbt.maharashtra.gov.in/SchemeData/SchemeData?str=E9DDFA703C38E51ADF6AE1F1FBCD6E5590683EDAFF0DF60958CB2C07261F364B)
- **Linked GR PDF:** [31.pdf](https://mahadbt.maharashtra.gov.in/PDF/31.pdf)
- **Stored `official_link` status:** `GENERIC_LOGIN`
- **Audit Evidence Status:** **Medium** — Medium on page criteria; Needs verification on scan-only details
- **JSON fields currently checked by matcher:** `admission_types`, `applicant_types`, `caste_categories`, `course_levels`, `course_types`, `disability_required`, `domicile`, `income_criteria`
- **Unchecked eligibility keys in JSON (never enforced in Phase 0):** `additional_conditions`
- **Unchecked top-level metadata:** `dependent_on=[12]`, `failure_rules`, `renewal_policy`, `course_constraints`
- **Phase 0 Outcome Ceiling (when no verified rule fails):** `needs_official_verification` (unchecked JSON conditions and/or GR review remain unresolved)
- **Audit Findings & Source Gaps:** The page requires VJNT/SBC, professional course, eligibility for the related Post-Matric scheme, the stated low-income threshold, and a qualifying hostel arrangement; it distinguishes government hostel admission from attached/private hostel or required non-availability proof. JSON has a broad Hosteller input and dependency on scheme 12, but dependency is not enforced and hostel type/certificate are unavailable. The GR is a scan marked CamScanner and not text-readable. **Correction:** verify precise income and hostel wording, then ask hostel type, admission/availability proof, and linked-scheme beneficiary status. **Confidence: Medium** on page criteria; **Needs verification** on scan-only details.

### 15. Rajarshi Chhatrapati Shahu Maharaj Merit Scholarship for students studying in 11th & 12th standard of VJNT & SBC category

- **Department:** OBC, SEBC, VJNT & SBC Welfare Department | **Selection type:** `standard`
- **MahaDBT 1.0 Detail Page:** [https://mahadbt.maharashtra.gov.in/SchemeData/SchemeData?str=E9DDFA703C38E51A91E82A5FCFBAAB0483ADB704B47ED161F43EE2545EC67678](https://mahadbt.maharashtra.gov.in/SchemeData/SchemeData?str=E9DDFA703C38E51A91E82A5FCFBAAB0483ADB704B47ED161F43EE2545EC67678)
- **Linked GR PDF:** [32.pdf](https://mahadbt.maharashtra.gov.in/PDF/32.pdf)
- **Stored `official_link` status:** `GENERIC_LOGIN`
- **Audit Evidence Status:** **Medium** — Medium on page facts; Needs verification on GR wording
- **JSON fields currently checked by matcher:** `admission_types`, `applicant_types`, `caste_categories`, `course_levels`, `disability_required`, `domicile`, `income_criteria`, `max_gap_years`, `min_previous_percentage`
- **Unchecked eligibility keys in JSON (never enforced in Phase 0):** `class_levels`, `previous_exam`
- **Unchecked top-level metadata:** `renewal_policy`
- **Phase 0 Outcome Ceiling (when no verified rule fails):** `needs_official_verification` (unchecked JSON conditions and/or GR review remain unresolved)
- **Audit Findings & Source Gaps:** The page says VJNT/SBC students in 11th/12th, at least 75% in SSC, Maharashtra resident, and no income limit; no academic gap is listed. JSON has class, percentage, and zero-gap fields, but the helper cannot bind percentage to SSC or check class/year. It does check the gap field. GR extraction was garbled Marathi, so exact gap and eligibility wording could not be independently confirmed. **Correction:** collect current class and SSC percentage; verify gap rule from a readable GR. **Confidence: Medium** on page facts; **Needs verification** on GR wording.

### 16. Post Matric Scholarship to OBC Students

- **Department:** OBC, SEBC, VJNT & SBC Welfare Department | **Selection type:** `standard`
- **MahaDBT 1.0 Detail Page:** [https://mahadbt.maharashtra.gov.in/SchemeData/SchemeData?str=E9DDFA703C38E51AB02E984835E89FEFDB316E301CE6A991F41C5D42B01A7D7E](https://mahadbt.maharashtra.gov.in/SchemeData/SchemeData?str=E9DDFA703C38E51AB02E984835E89FEFDB316E301CE6A991F41C5D42B01A7D7E)
- **Linked GR PDF:** [29.pdf](https://mahadbt.maharashtra.gov.in/PDF/29.pdf)
- **Stored `official_link` status:** `DIRECT_OK`
- **Audit Evidence Status:** **Medium** — Medium on page; Needs verification on GR specifics
- **JSON fields currently checked by matcher:** `admission_types`, `applicant_types`, `caste_categories`, `course_levels`, `course_types`, `disability_required`, `domicile`, `income_criteria`
- **Unchecked eligibility keys in JSON (never enforced in Phase 0):** `additional_conditions`, `family_constraints`
- **Unchecked top-level metadata:** `incompatible_with=['ALL']`, `failure_rules`, `renewal_policy`
- **Phase 0 Outcome Ceiling (when no verified rule fails):** `needs_official_verification` (unchecked JSON conditions and/or GR review remain unresolved)
- **Audit Findings & Source Gaps:** The page states OBC status, income up to ₹2.5 lakh, Maharashtra residence, approved post-matric course, CAP for professional admission, attendance, family-child limits, no concurrent award, and progression conditions. JSON represents many as prose, but only caste/income/course type/admission are partly checked; class XI/XII is absent and renewal/family/attendance are not enforced. The linked GR was inaccessible. **Correction:** add class, CAP route, family, award, attendance, and progression facts, and validate against the GR. **Confidence: Medium** on page; **Needs verification** on GR specifics.

### 17. Post Matric Scholarship to SBC Students

- **Department:** OBC, SEBC, VJNT & SBC Welfare Department | **Selection type:** `standard`
- **MahaDBT 1.0 Detail Page:** [https://mahadbt.maharashtra.gov.in/SchemeData/SchemeData?str=E9DDFA703C38E51ABD801C85A5E1070827B2230746448BA9CCB9B577565F338F](https://mahadbt.maharashtra.gov.in/SchemeData/SchemeData?str=E9DDFA703C38E51ABD801C85A5E1070827B2230746448BA9CCB9B577565F338F)
- **Linked GR PDF:** [29.pdf](https://mahadbt.maharashtra.gov.in/PDF/29.pdf)
- **Stored `official_link` status:** `GENERIC_LOGIN`
- **Audit Evidence Status:** **Medium** — Medium on page; Needs verification on GR additions
- **JSON fields currently checked by matcher:** `admission_types`, `applicant_types`, `caste_categories`, `course_levels`, `course_types`, `disability_required`, `domicile`, `income_criteria`
- **Unchecked eligibility keys in JSON (never enforced in Phase 0):** `additional_conditions`, `family_constraints`
- **Unchecked top-level metadata:** `incompatible_with=['ALL']`, `failure_rules`, `renewal_policy`
- **Phase 0 Outcome Ceiling (when no verified rule fails):** `needs_official_verification` (unchecked JSON conditions and/or GR review remain unresolved)
- **Audit Findings & Source Gaps:** The page describes SBC status, income up to ₹2.5 lakh, residence, approved post-matric course, professional CAP, attendance, family-child and duplicate-award restrictions, and renewal/progression rules. JSON has several textual conditions, but the matcher ignores them; it also omits School level. The shared linked GR URL was inaccessible. **Correction:** model and collect the required fact groups after GR verification; do not treat broad course-type matching as sufficient. **Confidence: Medium** on page; **Needs verification** on GR additions.

### 18. Tuition Fees and Examination Fees to OBC Students

- **Department:** OBC, SEBC, VJNT & SBC Welfare Department | **Selection type:** `standard`
- **MahaDBT 1.0 Detail Page:** [https://mahadbt.maharashtra.gov.in/SchemeData/SchemeData?str=E9DDFA703C38E51A19A7691F3B40AD4EE0F3DDA5DE324AC54819922BB3D36B63](https://mahadbt.maharashtra.gov.in/SchemeData/SchemeData?str=E9DDFA703C38E51A19A7691F3B40AD4EE0F3DDA5DE324AC54819922BB3D36B63)
- **Linked GR PDF:** [30.pdf](https://mahadbt.maharashtra.gov.in/PDF/30.pdf)
- **Stored `official_link` status:** `GENERIC_LOGIN`
- **Audit Evidence Status:** **Needs verification** — Needs verification on GR-dependent details; page readable
- **JSON fields currently checked by matcher:** `admission_types`, `applicant_types`, `caste_categories`, `course_levels`, `course_types`, `disability_required`, `domicile`, `income_criteria`
- **Unchecked eligibility keys in JSON (never enforced in Phase 0):** `additional_conditions`
- **Unchecked top-level metadata:** `failure_rules`, `renewal_policy`, `course_constraints`
- **Phase 0 Outcome Ceiling (when no verified rule fails):** `needs_official_verification` (unchecked JSON conditions and/or GR review remain unresolved)
- **Audit Findings & Source Gaps:** The page covers OBC post-matric tuition/exam benefits with course, institute, and admission-route restrictions; linked policy also has category/benefit changes. JSON uses a broad ₹8-lakh ceiling and professional/technical types; exact course, institution, quota, and admission conditions are not evaluated. The GR was inaccessible, so exact income boundary and current scope of girls’ benefit changes could not be verified. **Correction:** verify boundary and eligible-course/admission matrix against a readable GR, then enforce it. **Confidence: Needs verification** on GR-dependent details; page readable.

### 19. Tuition Fees and Examination Fees to SBC Students

- **Department:** OBC, SEBC, VJNT & SBC Welfare Department | **Selection type:** `standard`
- **MahaDBT 1.0 Detail Page:** [https://mahadbt.maharashtra.gov.in/SchemeData/SchemeData?str=E9DDFA703C38E51A1D7F9196D9D63BED796B8715593324631CD0734AB93952ED](https://mahadbt.maharashtra.gov.in/SchemeData/SchemeData?str=E9DDFA703C38E51A1D7F9196D9D63BED796B8715593324631CD0734AB93952ED)
- **Linked GR PDF:** [30.pdf](https://mahadbt.maharashtra.gov.in/PDF/30.pdf)
- **Stored `official_link` status:** `GENERIC_LOGIN`
- **Audit Evidence Status:** **Needs verification** — Needs verification for GR-only conditions; page readable
- **JSON fields currently checked by matcher:** `admission_types`, `applicant_types`, `caste_categories`, `course_levels`, `course_types`, `disability_required`, `domicile`, `income_criteria`
- **Unchecked eligibility keys in JSON (never enforced in Phase 0):** `additional_conditions`
- **Unchecked top-level metadata:** `failure_rules`, `renewal_policy`, `course_constraints`
- **Phase 0 Outcome Ceiling (when no verified rule fails):** `needs_official_verification` (unchecked JSON conditions and/or GR review remain unresolved)
- **Audit Findings & Source Gaps:** The page specifies SBC post-matric and approved-course/institution rules with different admission paths for professional/health/agricultural course groups. JSON has a broad ₹8-lakh ceiling and course types, but the helper ignores exact courses, institution approval, and admission quotas. The GR was inaccessible, so stored income boundary and exact course branches remain unverified. **Correction:** confirm GR thresholds and course matrix, then require exact course and route. **Confidence: Needs verification** for GR-only conditions; page readable.

### 20. Vocational Training Fee reimbursement for the OBC, SEBC, VJNT & SBC Welfare Department students

- **Department:** OBC, SEBC, VJNT & SBC Welfare Department | **Selection type:** `cap_dependent`
- **MahaDBT 1.0 Detail Page:** [https://mahadbt.maharashtra.gov.in/SchemeData/SchemeData?str=E9DDFA703C38E51A6BF9C803E998CF7698D365C08C21682615495BBF3667A9D0](https://mahadbt.maharashtra.gov.in/SchemeData/SchemeData?str=E9DDFA703C38E51A6BF9C803E998CF7698D365C08C21682615495BBF3667A9D0)
- **Linked GR PDF:** [86.pdf](https://mahadbt.maharashtra.gov.in/PDF/86.pdf)
- **Stored `official_link` status:** `GENERIC_LOGIN`
- **Audit Evidence Status:** **Medium** — Medium on page; Needs verification on GR detail
- **JSON fields currently checked by matcher:** `admission_types`, `applicant_types`, `caste_categories`, `course_levels`, `course_types`, `disability_required`, `domicile`, `income_criteria`
- **Unchecked eligibility keys in JSON (never enforced in Phase 0):** `additional_conditions`, `family_constraints`, `income_definition`
- **Unchecked top-level metadata:** `renewal_policy`, `seat_quota`
- **Phase 0 Outcome Ceiling (when no verified rule fails):** `needs_official_verification` (unchecked JSON conditions and/or GR review remain unresolved)
- **Audit Findings & Source Gaps:** The page describes PPP/central admission, no management quota, listed categories, family-income limit and non-creamy-layer condition, approved provider/course, two-child limit, attendance/exam/progress, and prior-benefit restrictions. JSON stores several as text, but none are enforced; cap_dependent only changes the badge. The form has no NCL, PPP, family count, provider approval, prior training benefit, attendance, or progress input. The GR had no extractable text. **Correction:** verify the GR and model these conditions as explicit fields and branches; do not use CAP availability as a proxy for PPP eligibility. **Confidence: Medium** on page; **Needs verification** on GR detail.

### 21. Post Matric Scholarship to the Girls Belonging to Other Backward Classes taking admission in Professional Courses

- **Department:** OBC, SEBC, VJNT & SBC Welfare Department | **Selection type:** `standard`
- **MahaDBT 1.0 Detail Page:** [https://mahadbt.maharashtra.gov.in/SchemeData/SchemeData?str=E9DDFA703C38E51A20E2AADEC5FCAFCAA9EF15C9E7BE6DA49EFF8397D1CB5063](https://mahadbt.maharashtra.gov.in/SchemeData/SchemeData?str=E9DDFA703C38E51A20E2AADEC5FCAFCAA9EF15C9E7BE6DA49EFF8397D1CB5063)
- **Linked GR PDF:** [91.pdf](https://mahadbt.maharashtra.gov.in/PDF/91.pdf)
- **Stored `official_link` status:** `DIRECT_OK`
- **Audit Evidence Status:** **Medium** — Medium on page; Needs verification for GR-only detail
- **JSON fields currently checked by matcher:** `admission_types`, `applicant_types`, `caste_categories`, `course_levels`, `course_types`, `disability_required`, `domicile`, `gender`, `income_criteria`
- **Unchecked eligibility keys in JSON (never enforced in Phase 0):** `additional_conditions`, `family_constraints`
- **Unchecked top-level metadata:** `incompatible_with=['ALL']`, `failure_rules`, `renewal_policy`
- **Phase 0 Outcome Ceiling (when no verified rule fails):** `needs_official_verification` (unchecked JSON conditions and/or GR review remain unresolved)
- **Audit Findings & Source Gaps:** The page requires OBC girl students, income up to ₹2.5 lakh, Maharashtra residence, professional-course admission through the applicable route, and progression/attendance and family conditions. JSON checks gender, caste, and income, but ignores family, attendance, failure/progression, and exact course/admission. The form has no course-specific or family details. The linked GR was inaccessible; its family wording could not be checked. **Correction:** resolve the family rule from an accessible GR and enforce confirmed progression and admission conditions. **Confidence: Medium** on page; **Needs verification** for GR-only detail.

### 22. Payment of Tuition Fees and Examination Fees to OBC Girls Pursuing Professional Courses

- **Department:** OBC, SEBC, VJNT & SBC Welfare Department | **Selection type:** `standard`
- **MahaDBT 1.0 Detail Page:** [https://mahadbt.maharashtra.gov.in/SchemeData/SchemeData?str=E9DDFA703C38E51A861D18FEEFAC4F5F6568CABC51F37B2D8E783259DE953673](https://mahadbt.maharashtra.gov.in/SchemeData/SchemeData?str=E9DDFA703C38E51A861D18FEEFAC4F5F6568CABC51F37B2D8E783259DE953673)
- **Linked GR PDF:** [92.pdf](https://mahadbt.maharashtra.gov.in/PDF/92.pdf)
- **Stored `official_link` status:** `GENERIC_LOGIN`
- **Audit Evidence Status:** **Needs verification** — Needs verification on inaccessible GR; page-level scope was readable
- **JSON fields currently checked by matcher:** `admission_types`, `applicant_types`, `caste_categories`, `course_levels`, `course_types`, `disability_required`, `domicile`, `gender`, `income_criteria`
- **Unchecked eligibility keys in JSON (never enforced in Phase 0):** `additional_conditions`
- **Unchecked top-level metadata:** `failure_rules`, `renewal_policy`, `course_constraints`
- **Phase 0 Outcome Ceiling (when no verified rule fails):** `needs_official_verification` (unchecked JSON conditions and/or GR review remain unresolved)
- **Audit Findings & Source Gaps:** The scheme page describes OBC girls pursuing eligible professional courses at recognized institutions with specified admission/course rules. JSON has a broad income ceiling and female restriction, but exact eligible course, institute, and route are not checked. The PDF was inaccessible, so exact income boundary and detailed admission/exclusion conditions are not independently verified. **Correction:** confirm these from the GR and add exact course/institution/admission inputs before presenting a match. **Confidence: Needs verification** on inaccessible GR; page-level scope was readable.

### 23. Dr Panjabrao Deshmukh Vastigruh Nirvah Bhatta Yojana (DTE)

- **Department:** Directorate of Technical Education | **Selection type:** `standard`
- **MahaDBT 1.0 Detail Page:** [https://mahadbt.maharashtra.gov.in/SchemeData/SchemeData?str=E9DDFA703C38E51A3D30C2CB15631E4E31F4E2AFF5E4258B33E89887D583052E](https://mahadbt.maharashtra.gov.in/SchemeData/SchemeData?str=E9DDFA703C38E51A3D30C2CB15631E4E31F4E2AFF5E4258B33E89887D583052E)
- **Linked GR PDF:** [25.pdf](https://mahadbt.maharashtra.gov.in/PDF/25.pdf)
- **Stored `official_link` status:** `GENERIC_LOGIN`
- **Audit Evidence Status:** **High** — High for detail-page criteria; GR text was available but Marathi interpretation deserves bilingual review
- **JSON fields currently checked by matcher:** `admission_types`, `applicant_types`, `caste_categories`, `course_levels`, `course_types`, `disability_required`, `domicile`, `income_criteria`, `max_gap_years`
- **Unchecked eligibility keys in JSON (never enforced in Phase 0):** `additional_conditions`, `family_constraints`, `special_categories`
- **Unchecked top-level metadata:** `renewal_policy`, `seat_quota`
- **Phase 0 Outcome Ceiling (when no verified rule fails):** `needs_official_verification` (unchecked JSON conditions and/or GR review remain unresolved)
- **Audit Findings & Source Gaps:** The page says Maharashtra domicile, eligible professional/technical diploma, degree or PG course, approved non-deemed/non-private institution, CAP admission, family income up to ₹8 lakh, two-child limit, at least 50% attendance (with a first-semester exception), and no gap of 2 or more years. JSON has a different non-professional ₹1-lakh special case, max_gap_years 2, and broad admission types; the helper accepts exactly two gap years and accepts Regular for a CAP-only condition. It ignores institution, attendance, family size, and bonafide status. **Correction:** split verified course/category branches, reject the 2-year boundary, and collect CAP, institute, attendance and family facts. **Confidence: High** for detail-page criteria; GR text was available but Marathi interpretation deserves bilingual review.

### 24. Rajarshi Chhatrapati Shahu Maharaj Shikshan Shulkh Shishyavrutti Yojna (EBC)

- **Department:** Directorate of Technical Education | **Selection type:** `standard`
- **MahaDBT 1.0 Detail Page:** [https://mahadbt.maharashtra.gov.in/SchemeData/SchemeData?str=E9DDFA703C38E51A7F4D327BDEB7125DE0BA4AE1C51180C272281017EBEF6F7C](https://mahadbt.maharashtra.gov.in/SchemeData/SchemeData?str=E9DDFA703C38E51A7F4D327BDEB7125DE0BA4AE1C51180C272281017EBEF6F7C)
- **Linked GR PDF:** [24.pdf](https://mahadbt.maharashtra.gov.in/PDF/24.pdf)
- **Stored `official_link` status:** `GENERIC_LOGIN`
- **Audit Evidence Status:** **Medium** — Medium; detail page readable, GR is large Marathi text and needs bilingual confirmation
- **JSON fields currently checked by matcher:** `admission_types`, `applicant_types`, `caste_categories`, `course_levels`, `course_types`, `disability_required`, `domicile`, `income_criteria`, `max_gap_years`
- **Unchecked eligibility keys in JSON (never enforced in Phase 0):** `additional_conditions`, `family_constraints`, `nationality`
- **Unchecked top-level metadata:** `renewal_policy`
- **Phase 0 Outcome Ceiling (when no verified rule fails):** `needs_official_verification` (unchecked JSON conditions and/or GR review remain unresolved)
- **Audit Findings & Source Gaps:** The page describes EBC/EWS technical or professional study through CAP, up to ₹8-lakh family income, approved non-deemed/non-private institute, family limit, attendance, and no-gap/course conditions. JSON allows Regular as well as CAP, while helper lets CAP match any Regular record; exact institute, family, other-award and attendance conditions are unchecked. max_gap_years 2 permits exactly two years despite page wording “2 or more.” **Correction:** make eligible course/admission branches explicit, reject two-year boundary if wording applies, and enforce institution/family/attendance. **Confidence: Medium**; detail page readable, GR is large Marathi text and needs bilingual confirmation.

### 25. Education Fee reimbursement for open category students affected due to SEBC and EWS reservation in medical and Dental colleges

- **Department:** Directorate of Medical Education and Research | **Selection type:** `standard`
- **MahaDBT 1.0 Detail Page:** [https://mahadbt.maharashtra.gov.in/SchemeData/SchemeData?str=E9DDFA703C38E51A4B35AA6BF0E14F175519B3FFB55DBFB0420845CFD04D6FA5](https://mahadbt.maharashtra.gov.in/SchemeData/SchemeData?str=E9DDFA703C38E51A4B35AA6BF0E14F175519B3FFB55DBFB0420845CFD04D6FA5)
- **Linked GR PDF:** [85.pdf](https://mahadbt.maharashtra.gov.in/PDF/85.pdf)
- **Stored `official_link` status:** `GENERIC_LOGIN`
- **Audit Evidence Status:** **Medium** — Medium for page rules; GR was extractable but largely Marathi, so exact interpretation of benefit limits needs review
- **JSON fields currently checked by matcher:** `admission_types`, `applicant_types`, `caste_categories`, `course_levels`, `course_types`, `disability_required`, `domicile`, `income_criteria`, `max_gap_years`
- **Unchecked eligibility keys in JSON (never enforced in Phase 0):** `additional_conditions`, `specific_courses`
- **Unchecked top-level metadata:** `failure_rules`, `renewal_policy`, `seat_quota`
- **Phase 0 Outcome Ceiling (when no verified rule fails):** `needs_official_verification` (unchecked JSON conditions and/or GR review remain unresolved)
- **Audit Findings & Source Gaps:** The page is specific to affected Open-category medical/dental admissions, CAP, and listed institution/course circumstances; it states no gap of 2 or more years and a limited selection/benefit cohort. JSON has specific-course/Medical-like constraints and a two-year maximum, but route cannot emit Medical and exact courses are ignored. The helper accepts two years and does not check institution or CAP/management admission. **Correction:** expose exact course, institution and route; use strict 2+ gap exclusion; confirm benefit cohort limit from GR. **Confidence: Medium** for page rules; GR was extractable but largely Marathi, so exact interpretation of benefit limits needs review.

### 26. Dr Panjabrao Deshmukh Hostel Maintenance Allowance

- **Department:** Directorate of Medical Education and Research | **Selection type:** `standard`
- **MahaDBT 1.0 Detail Page:** [https://mahadbt.maharashtra.gov.in/SchemeData/SchemeData?str=E9DDFA703C38E51A154AF155ACB2A8B2FDDAB7A49A24E2B13EFE22C60B340852](https://mahadbt.maharashtra.gov.in/SchemeData/SchemeData?str=E9DDFA703C38E51A154AF155ACB2A8B2FDDAB7A49A24E2B13EFE22C60B340852)
- **Linked GR PDF:** [34.pdf](https://mahadbt.maharashtra.gov.in/PDF/34.pdf)
- **Stored `official_link` status:** `GENERIC_LOGIN`
- **Audit Evidence Status:** **Medium** — Medium on page-level rules; Needs verification on GR-specific branches
- **JSON fields currently checked by matcher:** `admission_types`, `applicant_types`, `caste_categories`, `course_levels`, `course_types`, `disability_required`, `domicile`, `income_criteria`, `max_gap_years`
- **Unchecked eligibility keys in JSON (never enforced in Phase 0):** `additional_conditions`, `special_categories`, `specific_courses`
- **Phase 0 Outcome Ceiling (when no verified rule fails):** `needs_official_verification` (unchecked JSON conditions and/or GR review remain unresolved)
- **Audit Findings & Source Gaps:** The page lists medical/health course groups and approved institution types, income up to ₹8 lakh, and a higher allowance branch for parents meeting specified farmer/labour status. JSON lists exact course names under allowed_courses, but helper ignores that list; it accepts broad types, and route never outputs Medical. The form cannot capture parent status or institution type. The GR was inaccessible. **Correction:** add exact course, institution, hostel and parent-status inputs, and verify admission details from GR. **Confidence: Medium** on page-level rules; **Needs verification** on GR-specific branches.

### 27. Rajarshri Chhatrapati Shahu Maharaj Fee Reimbursement Scheme

- **Department:** Directorate of Medical Education and Research | **Selection type:** `standard`
- **MahaDBT 1.0 Detail Page:** [https://mahadbt.maharashtra.gov.in/SchemeData/SchemeData?str=E9DDFA703C38E51A85D4A975C5D5142BC657258E23D57FBDAD7167545F0B41EF](https://mahadbt.maharashtra.gov.in/SchemeData/SchemeData?str=E9DDFA703C38E51A85D4A975C5D5142BC657258E23D57FBDAD7167545F0B41EF)
- **Linked GR PDF:** [33.pdf](https://mahadbt.maharashtra.gov.in/PDF/33.pdf)
- **Stored `official_link` status:** `GENERIC_LOGIN`
- **Audit Evidence Status:** **Medium** — Medium on portal boundary; GR retrieved but precise Marathi conditions need review
- **JSON fields currently checked by matcher:** `admission_types`, `applicant_types`, `caste_categories`, `course_levels`, `course_types`, `disability_required`, `domicile`, `income_criteria`, `max_gap_years`
- **Unchecked eligibility keys in JSON (never enforced in Phase 0):** `additional_conditions`, `specific_courses`
- **Unchecked top-level metadata:** `renewal_policy`
- **Phase 0 Outcome Ceiling (when no verified rule fails):** `needs_official_verification` (unchecked JSON conditions and/or GR review remain unresolved)
- **Audit Findings & Source Gaps:** The page lists specific medical courses and category/income rules, including income strictly below ₹8 lakh. JSON uses max ₹800,000, and helper accepts exactly ₹8 lakh. It ignores exact course lists; route’s Medical type is unsupported, though broader Professional type can produce false positives. The linked GR is primarily Marathi in extraction. **Correction:** use exact course list, strict income comparison, and applicable admission/category condition. **Confidence: Medium** on portal boundary; GR retrieved but precise Marathi conditions need review.

### 28. Reimbursement of tuition fee and examination fee for girls under Rajarshri Chhatrapati Shahu Maharaj Tuition Fee Scholarship Scheme

- **Department:** Directorate of Medical Education and Research | **Selection type:** `standard`
- **MahaDBT 1.0 Detail Page:** [https://mahadbt.maharashtra.gov.in/SchemeData/SchemeData?str=E9DDFA703C38E51A8813422C6527A70BC8F386DEBD6292C54D5D3E063C32F598](https://mahadbt.maharashtra.gov.in/SchemeData/SchemeData?str=E9DDFA703C38E51A8813422C6527A70BC8F386DEBD6292C54D5D3E063C32F598)
- **Linked GR PDF:** [90.pdf](https://mahadbt.maharashtra.gov.in/PDF/90.pdf)
- **Stored `official_link` status:** `GENERIC_LOGIN`
- **Audit Evidence Status:** **Needs verification** — Needs verification for GR-dependent conditions; page scope is readable
- **JSON fields currently checked by matcher:** `admission_types`, `applicant_types`, `caste_categories`, `course_levels`, `course_types`, `disability_required`, `domicile`, `gender`, `income_criteria`, `max_gap_years`
- **Unchecked eligibility keys in JSON (never enforced in Phase 0):** `additional_conditions`, `specific_courses`
- **Unchecked top-level metadata:** `renewal_policy`
- **Phase 0 Outcome Ceiling (when no verified rule fails):** `needs_official_verification` (unchecked JSON conditions and/or GR review remain unresolved)
- **Audit Findings & Source Gaps:** The page describes listed medical courses and EBC/Open benefit scope with income below ₹8 lakh. The title and record make this a girls’ scheme, but public detail bullets do not fully establish every gender/admission branch; the GR was inaccessible. JSON uses inclusive max ₹8 lakh and a Medical type the route never emits; helper ignores exact courses. **Correction:** confirm gender/admission scope in a readable GR, use strict boundary if “below” is confirmed, and map exact courses. **Confidence: Needs verification** for GR-dependent conditions; page scope is readable.

### 29. Assistance to Meritorious Students Scholarship - Junior Level

- **Department:** Directorate of Higher Education | **Selection type:** `merit_based`
- **MahaDBT 1.0 Detail Page:** [https://mahadbt.maharashtra.gov.in/SchemeData/SchemeData?str=E9DDFA703C38E51AE6CC3420B0C53DCEB5F351B3D2A9E2CDC4ABAD8058B38786](https://mahadbt.maharashtra.gov.in/SchemeData/SchemeData?str=E9DDFA703C38E51AE6CC3420B0C53DCEB5F351B3D2A9E2CDC4ABAD8058B38786)
- **Linked GR PDF:** [13.pdf](https://mahadbt.maharashtra.gov.in/PDF/13.pdf)
- **Stored `official_link` status:** `GENERIC_LOGIN`
- **Audit Evidence Status:** **High** — High on page evidence; linked GR text extractable
- **JSON fields currently checked by matcher:** `admission_types`, `applicant_types`, `course_levels`, `course_types`, `disability_required`, `domicile`, `income_criteria`
- **Unchecked eligibility keys in JSON (never enforced in Phase 0):** `additional_conditions`, `eligible_classes`, `selection_criteria`
- **Unchecked top-level metadata:** `renewal_policy`
- **Phase 0 Outcome Ceiling (when no verified rule fails):** `needs_official_verification` (unchecked JSON conditions and/or GR review remain unresolved)
- **Audit Findings & Source Gaps:** The page requires class 11/12 and a qualifying top rank in the board examination; renewal has a percentage and next-class condition, with DHE sanction. JSON stores class and merit text, but course_types Any never matches, School type is null, and helper ignores class, rank, renewal and sanction. **Correction:** accept the school-level application, collect SSC/HSC rank and current class, and enforce renewal percentage/promotion and sanction. **Confidence: High** on page evidence; linked GR text extractable.

### 30. Education Concession to the Children of Ex-Servicemen

- **Department:** Directorate of Higher Education | **Selection type:** `standard`
- **MahaDBT 1.0 Detail Page:** [https://mahadbt.maharashtra.gov.in/SchemeData/SchemeData?str=E9DDFA703C38E51A7909EC2FB46546FC0ADC6852AEB8D3556C79D437D47E3A55](https://mahadbt.maharashtra.gov.in/SchemeData/SchemeData?str=E9DDFA703C38E51A7909EC2FB46546FC0ADC6852AEB8D3556C79D437D47E3A55)
- **Linked GR PDF:** [15.pdf](https://mahadbt.maharashtra.gov.in/PDF/15.pdf)
- **Stored `official_link` status:** `GENERIC_LOGIN`
- **Audit Evidence Status:** **High** — High (page and GR text available)
- **JSON fields currently checked by matcher:** `admission_types`, `applicant_types`, `course_levels`, `course_types`, `disability_required`, `domicile`, `income_criteria`
- **Unchecked eligibility keys in JSON (never enforced in Phase 0):** `additional_conditions`, `special_condition`
- **Phase 0 Outcome Ceiling (when no verified rule fails):** `needs_official_verification` (unchecked JSON conditions and/or GR review remain unresolved)
- **Audit Findings & Source Gaps:** The page requires the specified relationship to an ex-serviceman, a qualifying government/aided institution, Maharashtra study/residence conditions, and a DSSA certificate. JSON puts relationship/institution conditions in special text and sets applicant type to Dependent. The form has no relationship or institution field, and helper cannot match Dependent from Day Scholar/Hosteller choices. **Correction:** add relationship, certificate, institution type and study-location fields and evaluate verified conditions. **Confidence: High** (page and GR text available).

### 31. Eklavya Scholarship

- **Department:** Directorate of Higher Education | **Selection type:** `merit_based`
- **MahaDBT 1.0 Detail Page:** [https://mahadbt.maharashtra.gov.in/SchemeData/SchemeData?str=E9DDFA703C38E51A1655B141877065672B6A562E1EC5891E6D5A884AC6702F5D](https://mahadbt.maharashtra.gov.in/SchemeData/SchemeData?str=E9DDFA703C38E51A1655B141877065672B6A562E1EC5891E6D5A884AC6702F5D)
- **Linked GR PDF:** [16.pdf](https://mahadbt.maharashtra.gov.in/PDF/16.pdf)
- **Stored `official_link` status:** `GENERIC_LOGIN`
- **Audit Evidence Status:** **High** — High on detail page; linked GR text extractable
- **JSON fields currently checked by matcher:** `admission_types`, `applicant_types`, `course_levels`, `course_types`, `disability_required`, `domicile`, `employment_required`, `income_criteria`
- **Unchecked eligibility keys in JSON (never enforced in Phase 0):** `additional_conditions`, `min_percentage_by_stream`, `selection_criteria`
- **Phase 0 Outcome Ceiling (when no verified rule fails):** `needs_official_verification` (unchecked JSON conditions and/or GR review remain unresolved)
- **Audit Findings & Source Gaps:** The page requires postgraduate admission, income up to ₹75,000, stream-specific graduation marks (Arts/Commerce/Law at least 60%; Science at least 70%), Maharashtra study/residence conditions, and no part/full-time employment. JSON stores stream thresholds and unemployed requirement, but helper ignores min_percentage_by_stream; its single percentage input is not tied to graduation. The income form sends ₹1 lakh for every below-₹1-lakh applicant, so no true income below ₹75,000 can pass the ceiling. **Correction:** collect actual annual income and qualifying graduation stream/marks, current PG admission, study location and employment. **Confidence: High** on detail page; linked GR text extractable.

### 32. State Government Open Merit Scholarship

- **Department:** Directorate of Higher Education | **Selection type:** `merit_based`
- **MahaDBT 1.0 Detail Page:** [https://mahadbt.maharashtra.gov.in/SchemeData/SchemeData?str=E9DDFA703C38E51AED33CA69606C0CC2EF25388FB8EC7046E5E9B1E993657CEB](https://mahadbt.maharashtra.gov.in/SchemeData/SchemeData?str=E9DDFA703C38E51AED33CA69606C0CC2EF25388FB8EC7046E5E9B1E993657CEB)
- **Linked GR PDF:** [17.pdf](https://mahadbt.maharashtra.gov.in/PDF/17.pdf)
- **Stored `official_link` status:** `GENERIC_LOGIN`
- **Audit Evidence Status:** **High** — High (detail and GR text available)
- **JSON fields currently checked by matcher:** `admission_types`, `applicant_types`, `course_levels`, `course_types`, `disability_required`, `domicile`, `income_criteria`, `min_previous_percentage`
- **Unchecked eligibility keys in JSON (never enforced in Phase 0):** `additional_conditions`, `eligible_streams`, `selection_criteria`
- **Phase 0 Outcome Ceiling (when no verified rule fails):** `needs_official_verification` (unchecked JSON conditions and/or GR review remain unresolved)
- **Audit Findings & Source Gaps:** The page states Maharashtra residence/study, at least 60% in HSC, and eligible Arts/Commerce/Science/Law course groups with merit selection. JSON uses course_types Any and eligible_streams; Any fails literally and streams are ignored. The generic percentage is not tied to HSC. **Correction:** map allowed stream/course groups, require HSC score and Maharashtra study, and represent merit/selection limits as conditional rather than guaranteed eligibility. **Confidence: High** (detail and GR text available).

### 33. Scholarship to Meritorious Students possessing Mathematics / Physics

- **Department:** Directorate of Higher Education | **Selection type:** `merit_based`
- **MahaDBT 1.0 Detail Page:** [https://mahadbt.maharashtra.gov.in/SchemeData/SchemeData?str=E9DDFA703C38E51AE50D4D8851DF49C43E0ED43F316413C64DC359D08045E4DB](https://mahadbt.maharashtra.gov.in/SchemeData/SchemeData?str=E9DDFA703C38E51AE50D4D8851DF49C43E0ED43F316413C64DC359D08045E4DB)
- **Linked GR PDF:** [18.pdf](https://mahadbt.maharashtra.gov.in/PDF/18.pdf)
- **Stored `official_link` status:** `GENERIC_LOGIN`
- **Audit Evidence Status:** **Medium** — Medium; page readable, GR extraction available
- **JSON fields currently checked by matcher:** `admission_types`, `applicant_types`, `course_levels`, `course_types`, `disability_required`, `domicile`, `income_criteria`, `min_previous_percentage`
- **Unchecked eligibility keys in JSON (never enforced in Phase 0):** `additional_conditions`, `selection_criteria`
- **Phase 0 Outcome Ceiling (when no verified rule fails):** `needs_official_verification` (unchecked JSON conditions and/or GR review remain unresolved)
- **Audit Findings & Source Gaps:** The page requires Maharashtra study/residence, HSC Science, at least 60% overall and more than 60% separately in Mathematics and Physics, and merit selection. JSON has type Science and one 60% minimum; route cannot emit Science and helper does not enforce subject marks or HSC identity. JSON’s no-other-scholarship note was not visible in detail criteria and needs GR verification before treating as official. **Correction:** add Science stream and separate HSC subject marks; verify any duplicate-award rule from GR. **Confidence: Medium**; page readable, GR extraction available.

### 34. Government Vidyaniketan Scholarship

- **Department:** Directorate of Higher Education | **Selection type:** `merit_based`
- **MahaDBT 1.0 Detail Page:** [https://mahadbt.maharashtra.gov.in/SchemeData/SchemeData?str=E9DDFA703C38E51A63C8EB5C6B8591A03ACAAA73B08A2E9A0140E826A54AE104](https://mahadbt.maharashtra.gov.in/SchemeData/SchemeData?str=E9DDFA703C38E51A63C8EB5C6B8591A03ACAAA73B08A2E9A0140E826A54AE104)
- **Linked GR PDF:** [19.pdf](https://mahadbt.maharashtra.gov.in/PDF/19.pdf)
- **Stored `official_link` status:** `GENERIC_LOGIN`
- **Audit Evidence Status:** **Medium** — Medium; page and GR available, card condition needs verification
- **JSON fields currently checked by matcher:** `admission_types`, `applicant_types`, `course_levels`, `course_types`, `disability_required`, `domicile`, `income_criteria`, `min_previous_percentage`
- **Unchecked eligibility keys in JSON (never enforced in Phase 0):** `additional_conditions`, `selection_criteria`, `special_condition`
- **Phase 0 Outcome Ceiling (when no verified rule fails):** `needs_official_verification` (unchecked JSON conditions and/or GR review remain unresolved)
- **Audit Findings & Source Gaps:** The page requires 60% in 10th and passing 10th from a State Government Vidyaniketan; it describes a limited merit allocation. JSON records school type and 60% but helper ignores special_condition, so it cannot check school identity or entitlement card. course_types Any prevents all matches. It does not bind percentage to SSC. **Correction:** handle this school-level scheme explicitly, capture Vidyaniketan/SSC proof and mark, and show seat selection as conditional. The entitlement-card requirement in JSON was not visible on public detail and needs GR confirmation. **Confidence: Medium**; page and GR available, card condition needs verification.

### 35. State Government Daxshina Adhichatra Scholarship

- **Department:** Directorate of Higher Education | **Selection type:** `merit_based`
- **MahaDBT 1.0 Detail Page:** [https://mahadbt.maharashtra.gov.in/SchemeData/SchemeData?str=E9DDFA703C38E51A9D67A04BA966CE9B96F78E67437811F5BC8073C49AE8C141](https://mahadbt.maharashtra.gov.in/SchemeData/SchemeData?str=E9DDFA703C38E51A9D67A04BA966CE9B96F78E67437811F5BC8073C49AE8C141)
- **Linked GR PDF:** [20.pdf](https://mahadbt.maharashtra.gov.in/PDF/20.pdf)
- **Stored `official_link` status:** `GENERIC_LOGIN`
- **Audit Evidence Status:** **Medium** — Medium on institution/graduate scope; Needs verification for 60% threshold
- **JSON fields currently checked by matcher:** `admission_types`, `applicant_types`, `course_levels`, `course_types`, `disability_required`, `domicile`, `income_criteria`, `min_previous_percentage`
- **Unchecked eligibility keys in JSON (never enforced in Phase 0):** `additional_conditions`, `selection_criteria`, `special_condition`
- **Phase 0 Outcome Ceiling (when no verified rule fails):** `needs_official_verification` (unchecked JSON conditions and/or GR review remain unresolved)
- **Audit Findings & Source Gaps:** The page describes a graduate applicant studying in listed government colleges/universities in Maharashtra and a limited merit allocation. JSON requires 60% and enumerates institutions, but public detail does not state a 60% threshold. Helper ignores the institution list and literal Any course type rejects matches. **Correction:** do not enforce the JSON 60% until verified in GR; capture current/previous institution and validate the approved list; support the correct course level. **Confidence: Medium** on institution/graduate scope; **Needs verification** for 60% threshold.

### 36. Government Research Adhichatra

- **Department:** Directorate of Higher Education | **Selection type:** `merit_based`
- **MahaDBT 1.0 Detail Page:** [https://mahadbt.maharashtra.gov.in/SchemeData/SchemeData?str=E9DDFA703C38E51AF8D6D26D8FA7FEBA8680F51C3601BE8CE372CCCB64746C38](https://mahadbt.maharashtra.gov.in/SchemeData/SchemeData?str=E9DDFA703C38E51AF8D6D26D8FA7FEBA8680F51C3601BE8CE372CCCB64746C38)
- **Linked GR PDF:** [21.pdf](https://mahadbt.maharashtra.gov.in/PDF/21.pdf)
- **Stored `official_link` status:** `GENERIC_LOGIN`
- **Audit Evidence Status:** **Medium** — Medium; public page readable, GR text extractable but exception language needs review
- **JSON fields currently checked by matcher:** `admission_types`, `applicant_types`, `course_levels`, `course_types`, `disability_required`, `domicile`, `income_criteria`
- **Unchecked eligibility keys in JSON (never enforced in Phase 0):** `additional_conditions`, `percentage_rules`, `selection_criteria`, `special_condition`
- **Phase 0 Outcome Ceiling (when no verified rule fails):** `needs_official_verification` (unchecked JSON conditions and/or GR review remain unresolved)
- **Audit Findings & Source Gaps:** The page describes postgraduate-level marks (listed criteria include 60% with exceptions), Maharashtra residence, designated science institutions/universities, and limited institutional allocation. JSON has percentage exceptions, allowed institutions, PhD/research guide conditions and a merit allocation, but matcher ignores them. Route types cannot emit Research and form has no postgraduate marks, institution or guide field. **Correction:** verify exception thresholds and approved institution/guide list from GR, then collect PG and research details. **Confidence: Medium**; public page readable, GR text extractable but exception language needs review.

### 37. Education Concession to the Children Freedom Fighter

- **Department:** Directorate of Higher Education | **Selection type:** `standard`
- **MahaDBT 1.0 Detail Page:** [https://mahadbt.maharashtra.gov.in/SchemeData/SchemeData?str=E9DDFA703C38E51A0C88CA9F14E2BAB30E38CD07F22F76EE9DCCA97D78964A4C](https://mahadbt.maharashtra.gov.in/SchemeData/SchemeData?str=E9DDFA703C38E51A0C88CA9F14E2BAB30E38CD07F22F76EE9DCCA97D78964A4C)
- **Linked GR PDF:** [22.pdf](https://mahadbt.maharashtra.gov.in/PDF/22.pdf)
- **Stored `official_link` status:** `GENERIC_LOGIN`
- **Audit Evidence Status:** **High** — High on relationship and domicile page criteria; Medium on course scope
- **JSON fields currently checked by matcher:** `admission_types`, `applicant_types`, `course_levels`, `course_types`, `disability_required`, `domicile`, `freedom_fighter_relation`, `income_criteria`
- **Unchecked eligibility keys in JSON (never enforced in Phase 0):** `additional_conditions`
- **Unresolved top-level conditions (kept `needs_official_verification`):** `freedom_fighter_1965_broader_scope`, `freedom_fighter_1965_income_limit`, `freedom_fighter_1990_goa_liberation_extension`
- **Phase 0 Outcome Ceiling (when no verified rule fails):** `needs_official_verification` (unresolved 1965 broader beneficiary scope, 1965 income limit, 1990 Goa-Liberation extension, and `additional_conditions` remain; an accepted `freedom_fighter_relation` never yields `passes_verified_rules`)
- **Audit Findings & Source Gaps:** The page specifies eligible relation (son/daughter/wife/widow), Maharashtra domicile/study, and proof of freedom-fighter status. **Phase 4C.1 activated the verified core relationship rule:** `eligibility.freedom_fighter_relation` (evidence: MahaDBT 1.0 Scheme 37 detail page; GR MIS 1465-H dated 23.11.1965; 2004 departmental bifurcation GR in `22.pdf`) accepts `Son`, `Daughter`, `Wife`, `Widow`; explicit `None`/`Not applicable` fails `fails_verified_rule`; blank/missing requests `needs_student_information` (`freedom_fighter_relation`). A dedicated `freedom_fighter_relation` form field and backend allowlist (HTTP 400 on invalid values) were added; `is_dependent` and all other schemes are unchanged. Still open: 1965 broader beneficiary scope (freedom fighter himself, adopted/step children, grandchildren of pre-deceased sons), 1965 Rs 300/month income limit, 1990 Goa-Liberation extension, certificate authority, study outside Maharashtra, and exact course scope. **Correction:** keep those unresolved conditions at `needs_official_verification`; collect certificate and study-location details and validate course scope from GR. **Confidence: High** on relationship and domicile page criteria; **Medium** on course scope.

### 38. Jawaharlal Nehru University Scholarship

- **Department:** Directorate of Higher Education | **Selection type:** `merit_based`
- **MahaDBT 1.0 Detail Page:** [https://mahadbt.maharashtra.gov.in/SchemeData/SchemeData?str=E9DDFA703C38E51AAB02274CF2CA0B03BE063BF30732AFD192E705F070148D56](https://mahadbt.maharashtra.gov.in/SchemeData/SchemeData?str=E9DDFA703C38E51AAB02274CF2CA0B03BE063BF30732AFD192E705F070148D56)
- **Linked GR PDF:** [23.pdf](https://mahadbt.maharashtra.gov.in/PDF/23.pdf)
- **Stored `official_link` status:** `GENERIC_LOGIN`
- **Audit Evidence Status:** **High** — High (page and linked GR text available)
- **JSON fields currently checked by matcher:** `admission_types`, `applicant_types`, `course_levels`, `course_types`, `disability_required`, `domicile`, `income_criteria`
- **Unchecked eligibility keys in JSON (never enforced in Phase 0):** `additional_conditions`, `selection_criteria`, `special_condition`
- **Phase 0 Outcome Ceiling (when no verified rule fails):** `needs_official_verification` (unchecked JSON conditions and/or GR review remain unresolved)
- **Audit Findings & Source Gaps:** The page requires a Maharashtra student studying at JNU and pursuing JRF; criteria indicate one selection by JNU. JSON stores JNU/JRF as special conditions and a one-seat merit limit, but none are enforced. Route maps no course to Research, and form has no institution or JRF field. **Correction:** add institution and JRF status, ensure the correct course path, and present one-seat selection as conditional. **Confidence: High** (page and linked GR text available).

### 39. Assistance to Meritorious Students Scholarship - Senior Level

- **Department:** Directorate of Higher Education | **Selection type:** `merit_based`
- **MahaDBT 1.0 Detail Page:** [https://mahadbt.maharashtra.gov.in/SchemeData/SchemeData?str=E9DDFA703C38E51A081772910D526AF0EDDF60A95235BCA1E7C80233A30F725A](https://mahadbt.maharashtra.gov.in/SchemeData/SchemeData?str=E9DDFA703C38E51A081772910D526AF0EDDF60A95235BCA1E7C80233A30F725A)
- **Linked GR PDF:** [13.pdf](https://mahadbt.maharashtra.gov.in/PDF/13.pdf)
- **Stored `official_link` status:** `GENERIC_LOGIN`
- **Audit Evidence Status:** **High** — High (page and GR text available)
- **JSON fields currently checked by matcher:** `admission_types`, `applicant_types`, `course_levels`, `course_types`, `disability_required`, `domicile`, `income_criteria`
- **Unchecked eligibility keys in JSON (never enforced in Phase 0):** `additional_conditions`, `renewal_conditions`, `selection_criteria`, `special_condition`
- **Phase 0 Outcome Ceiling (when no verified rule fails):** `needs_official_verification` (unchecked JSON conditions and/or GR review remain unresolved)
- **Audit Findings & Source Gaps:** The page requires a top-ranking HSC student admitted after 12th; renewal requires the stated percentage and progression, and the page permits eligible Maharashtra students studying outside the state. JSON stores rank/admission/renewal text, but helper ignores it; Any course type causes false negatives. The form has no rank or DHE sanction input, and generic percentage is not tied to HSC/renewal. **Correction:** accept the relevant UG path and check HSC rank, admission, renewal percentage/promotion, and sanction. **Confidence: High** (page and GR text available).

### 40. Dr. Panjabrao Deshmukh Vasatigruh Nirvah Bhatta Yojna (DHE)

- **Department:** Directorate of Higher Education | **Selection type:** `cap_dependent`
- **MahaDBT 1.0 Detail Page:** [https://mahadbt.maharashtra.gov.in/SchemeData/SchemeData?str=E9DDFA703C38E51A1FA3AA7E67D54CF402FD88D88C64949C41EC3238C8545A71](https://mahadbt.maharashtra.gov.in/SchemeData/SchemeData?str=E9DDFA703C38E51A1FA3AA7E67D54CF402FD88D88C64949C41EC3238C8545A71)
- **Linked GR PDF:** [13.pdf](https://mahadbt.maharashtra.gov.in/PDF/13.pdf)
- **Stored `official_link` status:** `GENERIC_LOGIN`
- **Audit Evidence Status:** **Medium** — Medium; page readable, linked combined GR needs careful interpretation
- **JSON fields currently checked by matcher:** `admission_types`, `applicant_types`, `caste_categories`, `course_levels`, `course_types`, `disability_required`, `domicile`, `income_criteria`, `max_gap_years`
- **Unchecked eligibility keys in JSON (never enforced in Phase 0):** `additional_conditions`, `special_condition`
- **Unchecked top-level metadata:** `seat_quota`
- **Phase 0 Outcome Ceiling (when no verified rule fails):** `needs_official_verification` (unchecked JSON conditions and/or GR review remain unresolved)
- **Audit Findings & Source Gaps:** The page has different branches: professional students may qualify by registered-labour/small-farmer status or income up to ₹8 lakh; non-professional students have a ₹1-lakh income rule. It also states hosteller, family, approved-course, attendance/attempt, no-other-maintenance-benefit, and gap conditions. JSON only has an ₹8-lakh maximum and Professional/Technical types, so it omits non-professional branch and income alternatives. The helper ignores special status, family, hostel details and other benefit; max_gap_years 2 allows exactly two. **Correction:** implement verified conditional income branches and collect status, course, hostel and family/benefit facts; clarify gap boundary. **Confidence: Medium**; page readable, linked combined GR needs careful interpretation.

### 41. Rajarshi Chhatrapati Shahu Maharaj Shikshan Shulkh Shishyavrutti Scheme

- **Department:** Directorate of Higher Education | **Selection type:** `standard`
- **MahaDBT 1.0 Detail Page:** [https://mahadbt.maharashtra.gov.in/SchemeData/SchemeData?str=E9DDFA703C38E51AA86467549C6E0CFFDFD61E992C8610ED352EC9DEF886C9CD](https://mahadbt.maharashtra.gov.in/SchemeData/SchemeData?str=E9DDFA703C38E51AA86467549C6E0CFFDFD61E992C8610ED352EC9DEF886C9CD)
- **Linked GR PDF:** [12.pdf](https://mahadbt.maharashtra.gov.in/PDF/12.pdf)
- **Stored `official_link` status:** `GENERIC_LOGIN`
- **Audit Evidence Status:** **Medium** — Medium; detail page readable; large linked Marathi GR needs bilingual review
- **JSON fields currently checked by matcher:** `admission_types`, `applicant_types`, `caste_categories`, `course_levels`, `course_types`, `disability_required`, `domicile`, `income_criteria`, `max_gap_years`
- **Unchecked eligibility keys in JSON (never enforced in Phase 0):** `additional_conditions`
- **Phase 0 Outcome Ceiling (when no verified rule fails):** `needs_official_verification` (unchecked JSON conditions and/or GR review remain unresolved)
- **Audit Findings & Source Gaps:** The page describes Maharashtra and eligible border-area residents, income up to ₹8 lakh, General/SEBC and course-specific admission routes, recognized institutions, family limit, no duplicate scholarship, full-time study, exam-attempt and gap conditions. JSON’s broad Regular/CAP admission and Professional/Non-Professional types do not express course-specific route rules. Helper ignores family, recognition, attendance/attempt, mode and other-award conditions; it permits a two-year gap where page wording says no gap of 2 or more. **Correction:** make exact course/admission/institution branches and strict gap semantics explicit; collect family, mode, exam and award facts. **Confidence: Medium**; detail page readable; large linked Marathi GR needs bilingual review.

### 42. State Minority Scholarship Part II (DHE)

- **Department:** Minority Development Department | **Selection type:** `standard`
- **MahaDBT 1.0 Detail Page:** [https://mahadbt.maharashtra.gov.in/SchemeData/SchemeData?str=E9DDFA703C38E51A0D73B666D1DADFB476AD7228CCFCCECE862BCF76CF63E6DB](https://mahadbt.maharashtra.gov.in/SchemeData/SchemeData?str=E9DDFA703C38E51A0D73B666D1DADFB476AD7228CCFCCECE862BCF76CF63E6DB)
- **Linked GR PDF:** [14.pdf](https://mahadbt.maharashtra.gov.in/PDF/14.pdf)
- **Stored `official_link` status:** `DIRECT_OK`
- **Audit Evidence Status:** **Medium** — Medium on readable page criteria; Needs verification for PDF-only scope
- **JSON fields currently checked by matcher:** `admission_types`, `applicant_types`, `course_levels`, `disability_required`, `domicile`, `income_criteria`, `religion`
- **Unchecked eligibility keys in JSON (never enforced in Phase 0):** `additional_conditions`, `course_streams`
- **Phase 0 Outcome Ceiling (when no verified rule fails):** `needs_official_verification` (unchecked JSON conditions and/or GR review remain unresolved)
- **Audit Findings & Source Gaps:** The page describes eligible minority communities, Maharashtra study/domicile, and specified graduation/PG course groups. JSON lists six religions, ₹8-lakh income and Arts/Commerce/Science/Law/Education streams, plus 2,000 fresh applicants. Helper ignores streams and quota/selection cap; it cannot identify fresh vs renewal. The linked GR was inaccessible, so exact income, group/stream mapping and current quota details require confirmation. **Correction:** verify GR and collect stream, fresh/renewal and selection data; show a seat-limited result as conditional. **Confidence: Medium** on readable page criteria; **Needs verification** for PDF-only scope.

### 43. Scholarship for students of minority communities pursuing Higher and Professional courses (DTE)

- **Department:** Minority Development Department | **Selection type:** `standard`
- **MahaDBT 1.0 Detail Page:** [https://mahadbt.maharashtra.gov.in/SchemeData/SchemeData?str=E9DDFA703C38E51A2C489D8FEE1DE79D3D179EC97AB141825125A9561892EF10](https://mahadbt.maharashtra.gov.in/SchemeData/SchemeData?str=E9DDFA703C38E51A2C489D8FEE1DE79D3D179EC97AB141825125A9561892EF10)
- **Linked GR PDF:** [26.pdf](https://mahadbt.maharashtra.gov.in/PDF/26.pdf)
- **Stored `official_link` status:** `WRONG_LINK (see Section 3)`
- **Audit Evidence Status:** **Medium** — Medium; page and GR available, but GR is mostly Marathi and income needs confirmation
- **JSON fields currently checked by matcher:** `admission_types`, `applicant_types`, `course_levels`, `course_types`, `disability_required`, `domicile`, `income_criteria`, `religion`
- **Unchecked eligibility keys in JSON (never enforced in Phase 0):** `additional_conditions`
- **Phase 0 Outcome Ceiling (when no verified rule fails):** `needs_official_verification` (unchecked JSON conditions and/or GR review remain unresolved)
- **Audit Findings & Source Gaps:** The page/GR describes listed minority communities, Indian nationality/Maharashtra domicile, SSC passed in Maharashtra, bonafide recognized professional/technical study, allowed CAP or Institute Level route, and no concurrent scholarship/stipend. JSON has the listed communities and admission types, but official_link is wrong: it points to the DMER page for record 44. The form cannot select Institute Level or verify SSC location/institution/other award. The ₹8-lakh JSON ceiling was not established by public eligibility text reviewed and needs GR confirmation. **Correction:** fix link, verify income condition, add SSC location, exact course, route, recognition and duplicate-award inputs. **Confidence: Medium**; page and GR available, but GR is mostly Marathi and income needs confirmation.

### 44. Scholarship for students of minority communities pursuing Higher and Professional courses (DMER)

- **Department:** Minority Development Department | **Selection type:** `standard`
- **MahaDBT 1.0 Detail Page:** [https://mahadbt.maharashtra.gov.in/SchemeData/SchemeData?str=E9DDFA703C38E51A3DED9E25855FB26766A86AA048E5C167661433728284252E](https://mahadbt.maharashtra.gov.in/SchemeData/SchemeData?str=E9DDFA703C38E51A3DED9E25855FB26766A86AA048E5C167661433728284252E)
- **Linked GR PDF:** [35.pdf](https://mahadbt.maharashtra.gov.in/PDF/35.pdf)
- **Stored `official_link` status:** `GENERIC_LOGIN`
- **Audit Evidence Status:** **Medium** — Medium; GR text extractable
- **JSON fields currently checked by matcher:** `admission_types`, `applicant_types`, `course_levels`, `course_types`, `disability_required`, `domicile`, `income_criteria`, `religion`
- **Unchecked eligibility keys in JSON (never enforced in Phase 0):** `additional_conditions`, `allowed_courses`
- **Phase 0 Outcome Ceiling (when no verified rule fails):** `needs_official_verification` (unchecked JSON conditions and/or GR review remain unresolved)
- **Audit Findings & Source Gaps:** The page lists specific health/medical courses affiliated to MUHS or equivalent, income up to ₹8 lakh, minority eligibility and competitive/HSC admission conditions. JSON has an allowed-course list, but helper ignores it; it also accepts broad Professional courses, creating false positives, while route cannot produce Medical. JSON adds 30% girls reservation and outside-state-document conditions; these were not all established from visible page text and should be checked in GR before enforcement. The stored URL is generic login. **Correction:** use exact course list, map medical types, collect admission/affiliation and residence evidence, fix detail link, and distinguish eligibility from reservation. **Confidence: Medium**; GR text extractable.

### 45. Scholarship for students of minority communities pursuing Higher and Professional courses of MCAER Department

- **Department:** Minority Development Department | **Selection type:** `standard`
- **MahaDBT 1.0 Detail Page:** [https://mahadbt.maharashtra.gov.in/SchemeData/SchemeData?str=E9DDFA703C38E51A14D02B3B9D1B4C86EFDF20E447AB42D8B9E7FDA684F6DF59](https://mahadbt.maharashtra.gov.in/SchemeData/SchemeData?str=E9DDFA703C38E51A14D02B3B9D1B4C86EFDF20E447AB42D8B9E7FDA684F6DF59)
- **Linked GR PDF:** [88.pdf](https://mahadbt.maharashtra.gov.in/PDF/88.pdf)
- **Stored `official_link` status:** `GENERIC_LOGIN`
- **Audit Evidence Status:** **Medium** — Medium on page criteria; Needs verification for GR-only details
- **JSON fields currently checked by matcher:** `admission_types`, `applicant_types`, `course_levels`, `course_types`, `disability_required`, `domicile`, `income_criteria`, `religion`
- **Unchecked eligibility keys in JSON (never enforced in Phase 0):** `additional_conditions`
- **Phase 0 Outcome Ceiling (when no verified rule fails):** `needs_official_verification` (unchecked JSON conditions and/or GR review remain unresolved)
- **Audit Findings & Source Gaps:** The page states minority/nationality/domicile and SSC-in-Maharashtra requirements, bonafide recognized professional/technical study, CAP or Institute Level admission and no concurrent scholarship/stipend. JSON has Agriculture/Professional types, ₹8-lakh ceiling and two-child/no-other-award text, but income and child rules were not established from visible criteria and should be verified from GR. The helper ignores exact course, institute, admission, SSC location, family and duplicate-award conditions. **Correction:** confirm income/family/course matrix from GR, then collect and evaluate those facts. **Confidence: Medium** on page criteria; **Needs verification** for GR-only details.

## 5. Linked GR PDFs Requiring Resolution (from Audit)

All 45 corresponding MahaDBT 1.0 detail pages were inspected. Some linked GRs were inaccessible, scanned, or not reliably machine-readable. The scheme entries above mark affected conditions rather than treating JSON prose as official proof.

- PDF/3.pdf (scheme 3): extraction returned only one line.
- PDF/5.pdf (scheme 5): scanned/unreadable.
- PDF/6.pdf, PDF/7.pdf, PDF/8.pdf, PDF/9.pdf (schemes 7–10): no extractable text.
- PDF/29.pdf (schemes 12, 16, 17): inaccessible.
- PDF/30.pdf (schemes 13, 18, 19): inaccessible.
- PDF/31.pdf (scheme 14): scan-only / CamScanner label.
- PDF/32.pdf (scheme 15): extraction garbled Marathi.
- PDF/86.pdf (scheme 20): no extractable text.
- PDF/91.pdf and PDF/92.pdf (schemes 21–22): inaccessible.
- PDF/34.pdf and PDF/90.pdf (schemes 26 and 28): inaccessible.
- PDF/24.pdf, PDF/25.pdf, PDF/33.pdf, PDF/85.pdf (schemes 24, 23, 27, 25 respectively): retrieved, but substantial Marathi text means threshold/exception details need bilingual confirmation.
- PDF/12.pdf (scheme 41): retrieved, large Marathi document; page-level criteria were used where GR could not be confidently interpreted.
- PDF/14.pdf (scheme 42): inaccessible.
- PDF/26.pdf (scheme 43): retrieved, primarily Marathi; the stored income ceiling needs confirmation.

Where a detail page and linked GR appear to differ, or a GR could not be read, this audit does not resolve the policy conflict by assumption. Obtain a readable official copy or authoritative clarification before changing a boundary or adding a condition.

## 6. Deferred Items (Out of Scope for Phase 0)

The following audit findings are intentionally **not** modified in Phase 0:

1. **Income matching:** bracket upper-bound proxies, exact rupee input, strict `>`/`<` vs inclusive `<=`/`>=` bounds, and mutually exclusive `income_slabs`.
2. **Course & stream mapping:** preserving exact course code, adding Medical/Science/Agriculture/Research/School mappings, fixing literal `"Any"` handling, class/year/stream checks.
3. **Admission route logic:** removing blanket `CAP` ⊆ `Regular` assumption and supporting `Institute Level`, `PPP`, management quota, and health/agriculture routes.
4. **Gap-year & disability defaults:** strict `>= 2` gap exclusion where mandated by official wording, and removing the silent `40%` default for blank disability percentage.
5. **Cross-scheme & renewal rules:** enforcing `dependent_on`, `incompatible_with`, family-child limits, attendance, progression/failure, prior awards, special statuses, and merit/quota separation.
6. **Official link fixes:** repairing misdirected links on records 1 and 43 and replacing the 38 generic login links with verified MahaDBT 1.0 detail URLs.
7. **Frontend badge copy & presentation:** replacing unconditional “You are eligible” badges with outcome-specific labels in a later phase.

## 7. Phase 1 Income Implementation Notes & Review Corrections

- **Application-level income validation limit (`MAX_ANNUAL_INCOME = 100_000_000` / ₹10,00,00,000):**
  This whole-rupee range (`₹0` to `₹10,00,00,000`) enforced by the form (`#elig-income`), JavaScript (`student-eligibility.js`), Flask route (`_parse_exact_income` in `app/routes/student.py`), and helper (`_is_valid_income` in `app/utils/__init__.py`) is strictly an **application-level input validation guardrail**, **not** an official MahaDBT 1.0 scholarship eligibility threshold. Schemes without an official income ceiling still have no official cap.
- **Scheme 9 (Vocational Education Fee Reimbursement) — partially verified income:**
  The MahaDBT 1.0 detail page states an income threshold above `₹2.5 lakh`, so `income_criteria` (`min: 250000`, `min_op: "gt"`) remains active provisionally based on readable page text. However, the linked GR (`PDF/8.pdf`) returned no extractable text, and the upper `₹8 lakh` cap plus SSC-dependent benefit branch are **not** enforced; they remain flagged under `unverified_conditions: ["income_upper_cap_and_ssc_branch"]`, keeping matching results at `needs_official_verification`.
- **Scheme 23 (Dr Panjabrao Deshmukh Vastigruh Nirvah Bhatta Yojana — DTE) — partially verified income:**
  The MahaDBT 1.0 detail page states family income up to `₹8 lakh` for eligible professional/technical courses (`High` detail-page confidence), so `income_criteria` (`max: 800000`, `max_op: "lte"`) remains active. The stored `special_case: {"non_professional_courses_max": 100000}` is **not** evaluated because it is not established by the readable detail page and the Marathi GR (`PDF/25.pdf`) needs bilingual review; it remains flagged under `unverified_conditions: ["non_professional_income_branch"]`.
- **Scheme 40 (Dr. Panjabrao Deshmukh Vasatigruh Nirvah Bhatta Yojna — DHE):**
  The official page states an alternative qualification branch (registered-labour / marginal-farmer status **or** income up to `₹8 lakh` for professional courses, plus a `₹1 lakh` non-professional branch). Because the alternative branch is not yet collected or modeled, `rule_evidence.income_criteria` is set to `"needs_official_verification"` and premature `max_op` was removed so income alone cannot reject an applicant.
- **Schemes 3, 20, and 28:**
  All three remain marked `rule_evidence.income_criteria = "needs_official_verification"` and are completely skipped by the matcher. Premature `max_op` keys were removed until their linked GRs (`PDF/3.pdf`, `PDF/86.pdf`, `PDF/90.pdf`) are independently verified.

## 8. Phase 2 Step 1 — Course & Academic Data and Evidence Flags

*Scope note: Only `app/static/data/scholarships.json` and `docs/eligibility-rule-ledger.md` were modified in Phase 2 Step 1. No Python matcher, route (`COURSE_MAP`), HTML, JS, income, admission, gap-year, disability, or `official_link` changes were made.*

| Scheme ID & Name | Field(s) Modified | Exact Condition Represented | Evidence Status | Source / Reason for Uncertainty | Matcher Status in Step 1 |
|---|---|---|---|---|---|
| **26.** Dr Panjabrao Deshmukh Hostel Maintenance Allowance | `eligibility.specific_courses` | Normalized `'B.Sc Nursing'` → `'BSc Nursing'` (other exact health/medical course tokens preserved verbatim) | **Medium** (page list readable; GR inaccessible) | MahaDBT 1.0 detail page; `PDF/34.pdf` inaccessible | **Informational only** (`specific_courses` not yet evaluated) |
| **27.** Rajarshri Chhatrapati Shahu Maharaj Fee Reimbursement Scheme | `eligibility.specific_courses` | Normalized `'B.Sc Nursing'` → `'BSc Nursing'` (other exact health/medical course tokens preserved verbatim) | **Medium** (page list readable; Marathi GR) | MahaDBT 1.0 detail page; `PDF/33.pdf` primarily Marathi | **Informational only** (`specific_courses` not yet evaluated) |
| **28.** Reimbursement of tuition fee and examination fee for girls under Rajarshri Chhatrapati Shahu Maharaj Tuition Fee Scholarship Scheme | `eligibility.specific_courses` | Normalized `'B.Sc Nursing'` → `'BSc Nursing'` (other exact health/medical course tokens preserved verbatim) | **Needs verification** (GR inaccessible; page list readable) | MahaDBT 1.0 detail page; `PDF/90.pdf` inaccessible | **Informational only** (`specific_courses` not yet evaluated) |
| **31.** Eklavya Scholarship | `eligibility.previous_exam` | Added `previous_exam: "Graduation"`; preserved `min_percentage_by_stream: {"Arts": 60, "Commerce": 60, "Law": 60, "Science": 70}` | **High** | MahaDBT 1.0 detail page + extractable GR `PDF/16.pdf` | **Informational only** (not yet evaluated by matcher) |
| **32.** State Government Open Merit Scholarship | `eligibility.previous_exam` | Added `previous_exam: "HSC"` | **High** | MahaDBT 1.0 detail page + extractable GR `PDF/17.pdf` | **Informational only** (`min_previous_percentage: 60` remains active as before) |
| **33.** Scholarship to Meritorious Students possessing Mathematics / Physics | `eligibility.previous_exam`, `eligibility.eligible_streams`, `eligibility.subject_min_percentages`, `rule_evidence.subject_min_percentages`, `rule_evidence.hsc_stream` | `previous_exam: "HSC"`, `eligible_streams: ["Science"]` (current course stream), overall `min_previous_percentage: 60` (`>=`), `Mathematics > 60` (`op: "gt"`), `Physics > 60` (`op: "gt"`); marked `subject_min_percentages` and `hsc_stream` as `needs_official_verification` | **Medium / Partially verified** | Actual `PDF/18.pdf` (8 pp.) contains only the 2017 DBT GR (pp. 1–5), 7 Oct 1984 Nagpur/Amravati set-split GR (p. 6; detail page cites 07.10.1985), and 5 Feb 2004 rate-revision GR (pp. 7–8); the underlying eligibility GR (1971/1974/1985) is **not** attached. The official detail page's Eligibility bullet says `"more than 60% in Maths & Physics"`, while its Overview says `"having maths or physics as a main subject"` (50/50 sets). Duplicate-award note also remains unverified. | Overall HSC `>= 60%` remains **active** (consistently stated in both Overview and Eligibility on the official MahaDBT 1.0 detail page). Current course rules (`course_levels`, `course_types`, `eligible_streams`, `domicile`, `admission_types`, `applicant_types`) remain **active**. `subject_min_percentages` is **skipped** (must not auto-reject) and `hsc_stream` is **collected but not independently enforced**. |
| **34.** Government Vidyaniketan Scholarship | `eligibility.previous_exam` | Added `previous_exam: "SSC"` | **Medium** (page + GR available; entitlement-card condition remains unverified) | MahaDBT 1.0 detail page + `PDF/19.pdf` | **Informational only** (`min_previous_percentage: 60` remains active as before) |
| **35.** State Government Daxshina Adhichatra Scholarship | `rule_evidence.min_previous_percentage` | Marked `min_previous_percentage` (60%) as `needs_official_verification` | **Needs verification** | Public MahaDBT 1.0 detail page does **not** state a 60% threshold; requires confirmation in `PDF/20.pdf` | **Active skip** (no longer enforced by matcher) |
| **36.** Government Research Adhichatra | `rule_evidence.percentage_rules` | Marked `percentage_rules` (PG 60% rule and `BA`/`BSc`/`BEd` exception note) as `needs_official_verification` | **Medium / Needs verification** | `PDF/21.pdf` exception wording needs verification before enforcement | **Informational only / skipped** (never enforced) |
| **38.** Jawaharlal Nehru University Scholarship | `rule_evidence.course_levels`, `rule_evidence.course_types` | Marked `course_levels` (`['PG']`) and `course_types` (`['Research']`) as `needs_official_verification` | **Needs verification** (level/JRF representation unresolved) | MahaDBT 1.0 detail page + `PDF/23.pdf` require JRF/research track at JNU; JSON `PG` vs `Research` mapping unresolved | **Active skip** (both checks skipped by matcher) |
| **44.** Scholarship for students of minority communities pursuing Higher and Professional courses (DMER) | `rule_evidence.course_types`, `rule_evidence.allowed_courses` | Preserved original `course_types: ["Medical", "Professional"]` and `allowed_courses` (with `'BSc Nursing'`); marked both `course_types` and `allowed_courses` as `needs_official_verification` temporarily | **Medium / Temporary skip** (page + extractable GR `PDF/35.pdf`; exact matching pending Step 2/3) | Existing `COURSE_MAP` does not emit `"Medical"` yet; enforcing `["Medical"]` now would create false negatives for legitimate medical students. Exact Scheme 44 course matching will be implemented in a later step (Steps 2–3). | **Active skip** (cannot fail on `course_types` or claim `passes_verified_rules` via `allowed_courses`; stays `needs_official_verification`) |
| **45.** Scholarship for students of minority communities pursuing Higher and Professional courses of MCAER Department | `eligibility.course_types`, `rule_evidence.course_types` | Changed `["Agriculture", "Professional"]` → `["Agriculture"]` and marked `rule_evidence.course_types = "needs_official_verification"` | **Needs verification** (exact course matrix requires GR check) | MahaDBT 1.0 detail page + `PDF/88.pdf`; removes `Professional` misclassification without introducing an unverified exclusion | **Active skip** (`course_types` skipped by matcher until GR `PDF/88.pdf` and Step 2 mapping are confirmed) |

## 9. Phase 2 — Verified Medical Course Options & Unresolved Course Evidence

*Scope note: Added 6 unambiguous UG/PG course options to `#elig-course` and `COURSE_MAP`, normalized `&` spacing in `_normalize_token()`, and added `PG-MSc-Nursing` to `PG_GRADUATION_RULE_COURSES` in `student-eligibility.js`. No changes were made to `scholarships.json` eligibility rules or `rule_evidence` flags.*

| Course Code | Canonical Name | Level & Course Types | Explicitly Listed On (MahaDBT 1.0 Detail Pages) | GR Evidence Status | Status in App |
|---|---|---|---|---|---|
| `UG-BOTH` | `BOTH` | `UG` · `('Professional', 'Medical')` | **26, 27, 28, 44** | Not enumerated individually in `PDF/33.pdf` (27) or `PDF/35.pdf` (44); `PDF/34.pdf` (26, ~11.97 MB) unextracted; `PDF/90.pdf` (28) returns HTTP 404 | Added; active exact-course matching on 26–28; Scheme 44 remains `needs_official_verification` |
| `UG-BPO` | `BP&O` | `UG` · `('Professional', 'Medical')` | **26, 27, 28** (`"BP & O"`), **44** (`"BP&O"`) | Same GR caveats as above; `_normalize_token()` now normalizes `"BP & O"` and `"BP&O"` identically | Added; active exact-course matching on 26–28; Scheme 44 remains `needs_official_verification` |
| `UG-BASLP` | `BASLP` | `UG` · `('Professional', 'Medical')` | **26, 27, 28, 44** | Same GR caveats as above | Added; active exact-course matching on 26–28; Scheme 44 remains `needs_official_verification` |
| `PG-MSc-Nursing` | `MSc Nursing` | `PG` · `('Professional', 'Medical')` | **44 only** (absent from 26, 27, 28) | `PDF/35.pdf` (8 pp., 04 Oct 2022) covers recognized medical/paramedical PG courses generally without enumerating individual degree names | Added; kept distinct from `BSc Nursing` and `PB BSc Nursing`; fails 26–28 exact-course rules; Scheme 44 remains `needs_official_verification` |
| `UG-BPMT` | `BPMT` | `UG` · `('Professional', 'Medical')` | **44 only** (absent from 26, 27, 28) | Same as `MSc Nursing`; confirm whether any diploma variants exist under DMER | Added; fails 26–28 exact-course rules; Scheme 44 remains `needs_official_verification` |
| `UG-PB-BSc-Nursing` | `PB BSc Nursing` | `UG` · `('Professional', 'Medical')` | **44 only** (absent from 26, 27, 28) | Same as `MSc Nursing` | Added; kept distinct from `BSc Nursing` and `MSc Nursing`; fails 26–28 exact-course rules; Scheme 44 remains `needs_official_verification` |

### Intentionally Deferred Courses (Not Added)
- **`Ophthalmic Assistant`** (detail page spelling: `"OPTHALMIC ASST."`, Scheme 44 only): Course level is ambiguous (`Diploma` vs `UG`); Scheme 44 JSON currently declares `course_levels: ["UG", "PG"]`. Requires MUHS/DMER verification before adding.
- **`Optometry`** (detail page text: `"OPTOMETRY"`, Scheme 44 only): Degree vs diploma vs PG (`B.Optom` / `D.Optom` / `M.Optom`) is unspecified on the MahaDBT 1.0 detail page. Requires MUHS/DMER verification before adding.

### Additional GR Observations Recorded (Not Yet Implemented)
- **Scheme 27 (`PDF/33.pdf`, 7 pp.):** Contains SEBC extension GR (11 Jul 2019) and MBBS/BDS income-cap revision GR (28 Jun 2018, clause 3 refers generally to recognized health-science professional courses).
- **Scheme 44 (`PDF/35.pdf`, 8 pp., GR `अविवि २०२०/प्र.क्र.५०/का-६`, 04 Oct 2022):** Clause 1(२)(क) covers recognized medical/paramedical degree, diploma, and PG courses under DMER; clause 4(अ) allows non-CET students alongside CET students; clause 4(ब) states a two-child limit; clause 5(ग) requires SSC passed in Maharashtra; clauses 5(ख)/(घ) exclude paid internship/training periods and distance/part-time courses. Scheme 44 `rule_evidence.course_types` and `rule_evidence.allowed_courses` remain `needs_official_verification`.

## 10. Phase 2 Step 2B — Inactive Directorate Metadata Preparation

*Scope note: Added separate `COURSE_DIRECTORATE_MAP` (48 entries) in `app/routes/student.py` without changing `COURSE_MAP`, and added inactive `eligibility.eligible_directorates` + `rule_evidence.eligible_directorates = "needs_official_verification"` to Schemes `23, 24, 31, 41, 43, 44, 45` only. `eligible_directorates` is **NOT** in `_ACTIVE_RULE_KEYS`; matcher behavior is completely unchanged.*

### Scheme Metadata Added (All Inactive via `rule_evidence`)

| Scheme ID | Name | `eligible_directorates` | `rule_evidence.eligible_directorates` | Evidence Basis | Unresolved Evidence / Notes |
|---:|---|---|---|---|---|
| **23** | Dr Panjabrao Deshmukh Vastigruh Nirvah Bhatta Yojana (DTE) | `["DTE"]` | `needs_official_verification` | Live portal *"implemented by Technical Education"*; `12.pdf` p. 23 cl. 54 budget head `2203` | Base 13 Oct 2016 GR not in `25.pdf` pp. 1–25; DOA gap (no separate DOA scheme record); JSON `admission_types` / stray ₹1L note remain tracked separately |
| **24** | Rajarshi Chhatrapati Shahu Maharaj Shikshan Shulkh Shishyavrutti Yojna (EBC) | `["DTE", "DOA"]` | `needs_official_verification` | `12.pdf` p. 12 / `24.pdf` p. 13 cl. 4 (DTE + DOA, excl. DMER/Ayush/DHE/MCAER) | Separate DOA portal workflow and `UG-BFA` split need clarification; JSON `admission_types` (`Regular` vs `CAP`) tracked separately |
| **31** | Eklavya Scholarship | `["DHE"]` | `needs_official_verification` | `16.pdf` pp. 6–7, 11 (Arts/Commerce/Law/Science PG; DBT Appendix अ item 5) | `B.Ed.` exclusion, part-time work contradiction (`<= 50%` of scholarship in GR), and 50% vs 55% renewal tracked separately |
| **41** | Rajarshi Chhatrapati Shahu Maharaj Shikshan Shulkh Shishyavrutti Scheme | `["DHE"]` | `needs_official_verification` | `12.pdf` pp. 10–12 cl. 2; App. A Sr. 18–250 & App. B Sr. 24–86 (`DHE` rows only) | Live portal HTTP 500; Appendix C non-operational list; `UG-BFA` DHE/DOA split; `Regular` vs `CAP` split |
| **43** | Scholarship for students of minority communities (DTE) | `["DTE"]` | `needs_official_verification` | `26.pdf` pp. 7–8 cl. 4(ड)/7 (DTE nodal slice of Minority umbrella GR) | `official_link` still points to DMER Scheme 44; `income_criteria <= 8L` confirmed in GR but still skipped pending data step |
| **44** | Scholarship for students of minority communities (DMER) | `["DMER"]` | `needs_official_verification` | `35.pdf` pp. 7–8 cl. 4(ड)/7 (DMER nodal slice) | Review-only: `course_types`, `allowed_courses`, and `eligible_directorates` all remain `needs_official_verification` |
| **45** | Scholarship for students of minority communities (MCAER) | `["MCAER"]` | `needs_official_verification` | `88.pdf` pp. 7–8 cl. 4(ड)/7 (MCAER nodal slice) | Review-only: `income_criteria`, `course_types`, and `eligible_directorates` all remain `needs_official_verification` |

*Cross-directorate schemes **1–22**, **30**, **37**, and **39** intentionally have **no** `eligible_directorates` metadata. Scheme **40** is held pending missing governing GR in `13.pdf`.*

### `COURSE_DIRECTORATE_MAP` Evidence Classification Summary (48 Codes)
- **`confirmed` (23):** `UG-BE-BTech`, `UG-BArch`, `UG-BPharm`, `UG-MBBS`, `UG-BDS`, `UG-BPT`, `UG-BSc-Nursing`, `UG-BSc-Agri`, `UG-LLB`, `UG-BA`, `UG-BCom`, `UG-BSc`*, `UG-BJMC`, `PG-MPharm`, `PG-MCA`, `PG-MBA`*, `PG-LLM`, `PG-MA`, `PG-MCom`, `PG-MSc`*, `Diploma-Engg`, `Diploma-Pharm`, `Diploma-Hotel` (*also flagged `needs_institution_info=True`).
- **`multi_ambiguous` (6 — multiple possible directorates; NOT proof of match):** `School-11-12` (`School Education`, `Skill Development`), `UG-BFA` (`DHE`, `DOA`), `UG-BEd` (`DHE`, `School Education`), `UG-BAMS`/`UG-BHMS`/`UG-BUMS` (`DMER`, `Ayush`).
- **`partial_portal_only` (7):** `UG-PB-BSc-Nursing`, `UG-BOTH`, `UG-BPO`, `UG-BASLP`, `UG-BPMT`, `PG-MD-MS`, `PG-MSc-Nursing` (all `DMER`; GR course-level enumeration incomplete).
- **`unverified` (4 — known course, unknown authority; `needs_exact_course=False`):** `UG-BCA`, `UG-BBA`, `PG-ME-MTech`, `ITI`.
- **`generic_ambiguous` (8 — generic/combined; `needs_exact_course=True`):** `UG-Other-Prof`, `UG-Other-NonProf`, `PG-Other-Prof`, `PG-Other-NonProf`, `Diploma-Other`, `PhD-Tech`, `PhD-Prof`, `PhD-NonProf`.

## 11. Phase 2 Step 2C — Directorate Matcher Activation (Wave 1)

*Scope note: Added `"eligible_directorates"` to `_ACTIVE_RULE_KEYS` and implemented fail-safe Rule `6e` in `app/utils/__init__.py`. Passed `COURSE_DIRECTORATE_MAP` metadata from `app/routes/student.py` with backend-derived `"institution_authority_verified": False` (never accepted from client payloads, query params, or form data). Removed `rule_evidence.eligible_directorates` on Schemes **23, 31, 41, and 43 only**.*

| Scheme ID | `eligible_directorates` | Rule `6e` Status in Step 2C | Preserved Unresolved Conditions |
|---:|---|---|---|
| **23** | `["DTE"]` | **Active** | `admission_types` (`Regular` vs `CAP`), stray `non_professional_courses_max: 100000`, base 13 Oct 2016 GR gap, DOA gap, `unverified_conditions` |
| **24** | `["DTE", "DOA"]` | **Inactive** (`rule_evidence.eligible_directorates = "needs_official_verification"`) | Separate DOA portal workflow & `UG-BFA` split; `admission_types` (`Regular` vs `CAP`) |
| **31** | `["DHE"]` | **Active** | `B.Ed.` exclusion, part-time work contradiction, `50%` vs `55%` renewal, `additional_conditions`, `selection_criteria` |
| **41** | `["DHE"]` | **Active** | Live page HTTP 500, Appendix C non-operational list, `Regular` vs `CAP` split, `additional_conditions` |
| **43** | `["DTE"]` | **Active** | `rule_evidence.income_criteria = "needs_official_verification"`, wrong `official_link`, `Institute Level` form option gap, `additional_conditions` |
| **44** | `["DMER"]` | **Inactive** (`rule_evidence.eligible_directorates = "needs_official_verification"`) | `course_types`, `allowed_courses`, `PDF/35.pdf` discrepancies |
| **45** | `["MCAER"]` | **Inactive** (`rule_evidence.eligible_directorates = "needs_official_verification"`) | `income_criteria`, `course_types`, `PDF/88.pdf` course scope |
| **40** | *(none)* | **Untouched** | `rule_evidence.income_criteria = "needs_official_verification"`, missing GR in `13.pdf`, portal header contradiction |
| **1–22, 30, 37, 39** | *(none)* | **Cross-directorate (untouched)** | Existing welfare & cross-directorate rules preserved |

### Rule `6e` Fail-Safe Guarantees
- **`needs_institution_info=True` (`UG-BSc`, `PG-MBA`, `PG-MSc`)** is checked **before** directorate disjointness: while `institution_authority_verified` is `False`, Rule `6e` records `"eligible_directorates"` in `unverified_conditions` (`needs_official_verification`) and never emits `fails_verified_rule` or `passes_verified_rules`.
- **`confirmed` (`needs_institution_info=False`, 20 codes):** Disjoint → `fails_verified_rule`; matching → passes Rule `6e`.
- **`generic_ambiguous` (8 codes):** Records `missing_student_info: ["course_code"]` (`needs_student_information`); never fails Rule `6e`.
- **`multi_ambiguous` (6), `partial_portal_only` (7), `unverified` (4):** Never fail Rule `6e` and never auto-match (`needs_official_verification`). `unverified` does **not** add `course_code` to `missing_student_info`.
- **Missing/legacy directorate metadata:** Fails safely to `needs_official_verification`.

## 12. Phase 3B.1 — Admission-Type Corrections (Schemes 23 and 24)

*Scope note: Updated `eligibility.admission_types` from `["Regular"]` to `["CAP"]` on Schemes **23** and **24** only in `app/static/data/scholarships.json`. No matcher, route, frontend, or other scheme fields were modified.*

| Scheme ID & Name | Field Modified | Before → After | Official Evidence | Other Admission-Related Fields Inspected (Unchanged) |
|---:|---|---|---|---|
| **23.** Dr Panjabrao Deshmukh Vastigruh Nirvah Bhatta Yojana (DTE) | `eligibility.admission_types` | `["Regular"]` → `["CAP"]` | `25.pdf` p. 3 (GR `पनियो-२०२३/प्र.क्र.१८६/तांशि-४`, 05 Jan 2024): CAP mandatory, excluding management/institute-level quota | `documents_required` includes `"CAP Related Document"` (consistent); `additional_conditions` notes `"CAP/DSE applicable for certain courses"` (prose only, DSE is also centralized/CAP under DTE); `seat_quota.cap_dependent` remains `false` (informational badge flag); stray `income_criteria.special_case.non_professional_courses_max: 100000` intentionally left unchanged for separate step |
| **24.** Rajarshi Chhatrapati Shahu Maharaj Shikshan Shulkh Shishyavrutti Yojna (EBC) *(DTE)* | `eligibility.admission_types` | `["Regular"]` → `["CAP"]` | `24.pdf` p. 13, cl. 4 (GR `संकीर्ण-२०१७/प्र.क्र.३३२/तांशि-४`, 07 Oct 2017): CAP mandatory, excluding management/institute-level quota | `additional_conditions` states `"CAP admission mandatory"` and `documents_required` includes `"CAP Related Document"` (both now consistent); `seat_quota.cap_dependent` remains `false`; `eligible_directorates: ["DTE", "DOA"]` remains **inactive** via `rule_evidence.eligible_directorates = "needs_official_verification"` |

*Note: Scheme **13** (`Tuition Fees and Examination Fees to VJNT Students`) was **not** modified.*

## 13. Phase 3B.2 — Strict Gap-Year Boundary (Scheme 25)

*Scope note: Added `eligibility.max_gap_years_op: "lt"` on Scheme **25** only in `app/static/data/scholarships.json`, and updated Rule `13` in `app/utils/__init__.py` to honor an optional `max_gap_years_op` (defaulting to inclusive `"lte"` for all other schemes). Added `"max_gap_years_op"` to `_ACTIVE_RULE_KEYS` so it is not flagged as an unverified key.*

| Scheme ID & Name | Field(s) Modified | Before → After | Official Evidence | Effect |
|---:|---|---|---|---|
| **25.** Education Fee reimbursement for open category students affected due to SEBC and EWS reservation in medical and Dental colleges | `eligibility.max_gap_years_op` (alongside existing `max_gap_years: 2`) | Implicit `<= 2` → explicit `< 2` (`"lt"`) | MahaDBT 1.0 detail page (documented in Section 6, entry 25) and JSON `additional_conditions`: *"Applicant must not have academic gap of 2 or more years"* | `0` and `1` gap years pass the gap rule; `2` and `3` gap years fail `max_gap_years`; missing/blank gap years return `needs_student_information`. All other 44 schemes retain default inclusive `<=` gap-year behavior. |

## 14. Phase 3B.3 — Scheme 43 Income Activation & Official Link Correction

*Scope note: Updated Scheme **43** only in `app/static/data/scholarships.json`. Scheme **45**, matcher logic, frontend files, and orphan handling were not modified.*

| Scheme ID & Name | Field(s) Modified | Before → After | Official Evidence |
|---:|---|---|---|
| **43.** Scholarship for students of minority communities pursuing Higher and Professional courses (DTE) | `eligibility.income_criteria`, `rule_evidence`, `official_link` | `income_criteria`: `{"max": 800000, "min": null}` (skipped) → `{"max": 800000, "min": null, "max_op": "lte"}` (**active**); removed `rule_evidence.income_criteria` (and now-empty `rule_evidence` object); `official_link`: DMER Scheme 44 URL (`...4252E`) → DTE Scheme 43 URL (`...EF10`) | • Live MahaDBT 1.0 DTE page (`...EF10`, heading *Part-I Technical Course (DTE)*, links `/PDF/26.pdf`), eligibility bullet `g)`: *"The Total Annual Income of Family / Guardian should not be more than 8 Lakhs."*<br>• `26.pdf` p. 7, cl. 4(इ) (GR `अविवि २०२०/प्र.क्र.५०/का-६`, 04 Oct 2022): *"वार्षिक उत्पन्न रु ८.०० लक्ष वा त्यापेक्षा कमी"* (*Rs. 8.00 lakh or less*).<br>• `26.pdf` pp. 26–27 (GR `अविवि-२०१८/प्र.क्र.१८३/का-६`, 03 Nov 2018): raised cap ₹6L → ₹8L (superseding 2011 ₹2.5L on p. 19 cl. क(10) and 2015 ₹6L on pp. 15–16).<br>• `26.pdf` pp. 1–4 (Corrigendum, 27 Mar 2023): leaves ₹8.00 lakh cap unchanged. |

### Orphan (`अनाथ`) Provision — Documentation Exception Only
- Per `26.pdf` p. 9, cl. 9(4), if a student's parents are deceased and submitting a parental income certificate is difficult, the institution verifies the other required documents and recommends the case to the competent authority for case-by-case eligibility certification.
- **This is strictly a documentation/certificate-submission exception, NOT an income-limit exemption or higher-income branch.** No orphan exemption flag or form field is implemented in Phase 3B.3; leaving income blank safely yields `needs_student_information: ["income"]`.

### Remaining Unresolved Conditions on Scheme 43
- `Institute Level` admission option still absent from `#elig-admission`; non-CET clause (`26.pdf` p. 6 cl. 4(अ)), 2-child limit (`p. 2 cl. 4(ब)`), SSC passed in MH (`p. 7 cl. 5(ग)`), no concurrent scholarship (`cl. 5(क)`), no distance/part-time (`cl. 5(घ)`), and 50% attendance (`p. 10 cl. 8`) remain uncollected (`additional_conditions` keeps non-failing results at `needs_official_verification`).

## 15. Phase 3B.4 — Scheme 45 Income Activation & Official Link Correction

*Scope note: Updated Scheme **45** only in `app/static/data/scholarships.json`. Scheme **43**, directorate matching, course-type matching, matcher logic, frontend files, and orphan handling were not modified.*

| Scheme ID & Name | Field(s) Modified | Before → After | Official Evidence |
|---:|---|---|---|
| **45.** Scholarship for students of minority communities pursuing Higher and Professional courses of MCAER Department | `eligibility.income_criteria`, `rule_evidence.income_criteria`, `official_link` | `income_criteria`: `{"max": 800000, "min": null}` (skipped) → `{"max": 800000, "min": null, "max_op": "lte"}` (**active**); removed **only** `rule_evidence.income_criteria` (kept `course_types` and `eligible_directorates` as `needs_official_verification`); `official_link`: generic `login/login` → MCAER Scheme 45 URL (`...DF59`) | • Live MahaDBT 1.0 MCAER page (`...DF59`, heading *Scholarship for student communities pursuing higher and Professional Courses (MCAER)*, links `/PDF/88.pdf`), eligibility bullet `g)`: *"The Total Annual Income of Family / Guardian should not be more than 8 Lakhs."*<br>• `88.pdf` p. 3, cl. 4(इ) (GR `अविवि २०२०/प्र.क्र.५०/का-६`, 04 Oct 2022; byte-for-byte identical to `35.pdf`, 8 pp.): *"या शिष्यवृत्ती योजनेचा लाभ घेण्यासाठी संबंधित अल्पसंख्याक विद्यार्थ्यांच्या कुटुंबाचे सर्व स्रोतांद्वारे मिळणारे वार्षिक उत्पन्न रु ८.०० लक्ष वा त्यापेक्षा कमी असेल असे विद्यार्थी या योजनेसाठी पात्र राहतील."* (*annual family income from all sources is ₹8.00 lakh or less*).<br>• `88.pdf` p. 3, cl. 4(ड) & p. 4, cl. 7(4) & p. 5, cl. 9(1): designates DG, MCAER, Pune as nodal officer for agricultural university courses. |

### Orphan (`अनाथ`) Provision — Documentation Exception Only
- Per `88.pdf` p. 5, cl. 9(4), if a student's parents are deceased and submitting a parental income certificate is difficult, the institution verifies the other required documents and recommends the case to the competent authority for case-by-case eligibility certification.
- **This is strictly a documentation/certificate-submission exception, NOT an income-limit exemption or higher-income branch.** No orphan exemption flag or form field is implemented in Phase 3B.4; leaving income blank safely yields `needs_student_information: ["income"]`.

### Corrigendum Note (`88.pdf`)
- Unlike `26.pdf` (pp. 1–4), `88.pdf` (8 pp.) does **not** include the 27 March 2023 corrigendum (`अविवि २०२०/प्र.क्र.५०/का-६`). That corrigendum (verified in `26.pdf` p. 2 for the same umbrella GR) does not change the ₹8.00 lakh cap; it updates the 2-child wording, moves SSC-from-MH into eligibility, and tightens cl. 8(4) income-certificate documentation (Tahsildar/competent authority + certified ITR copy if parents are taxpayers).

### Existing Gaps Preserved (Not Fixed in Phase 3B.4)
- **`Diploma` level gap:** `88.pdf` p. 2, cl. 1(2)(ग) covers full-time agricultural degree, **diploma**, and PG courses, whereas Scheme 45 JSON currently lists `course_levels: ["UG", "PG"]` only (and the live page mentions Graduation / Post Graduation Degree).
- **`Institute Level` admission gap:** `#elig-admission` still offers only `Regular` and `CAP`, omitting `Institute Level` required by Scheme 45 (`["CAP", "Institute Level"]`).
- **Inactive rules kept unverified:** `rule_evidence.course_types` and `rule_evidence.eligible_directorates` remain `needs_official_verification`. Non-CET clause (`cl. 4(अ)`), 2-child limit (`cl. 4(ब)`), SSC passed in MH (`cl. 5(ग)`), no concurrent scholarship (`cl. 5(क)`), no paid internship (`cl. 5(ख)`), no distance/part-time (`cl. 5(घ)`), 50% attendance (`cl. 8`), and 2+ full failures (`cl. 11`) remain uncollected.

## 16. Phase 4B.2 — Verified School Eligibility (Schemes 1, 7, 8)

*Scope note: Updated only Schemes **1**, **7**, and **8** in `app/static/data/scholarships.json` by appending `"School"` to `eligibility.course_levels` and `eligibility.course_types`. No other scheme, eligibility condition, matcher, route, frontend, income, admission, gap-year, or renewal rule was modified. Schemes **2, 12, 13, 16, 17, 18, 19** remain without School eligibility.*

| Scheme ID & Name | Field(s) Modified | Before → After | Official Evidence |
|---:|---|---|---|
| **1.** Government Of India Post-Matric Scholarship (SC, SJSA) | `eligibility.course_levels`, `eligibility.course_types` | `course_levels`: `["UG","PG","Diploma","ITI","PhD"]` → appended `"School"`; `course_types`: `["Professional","Non-Professional","Technical"]` → appended `"School"` | • `1.pdf` (57 pp.) GR `भासशी-२०२१/प्र.क्र.१५६/शिक्षण-१`, **7 Jul 2023** (adopting GoI March 2021 Guidelines): **p. 4**, cl. `4`; **p. 10**, cl. `3(d)`; **p. 11**, cl. `4.2(vi)`.<br>• **p. 10**, cl. `3(d)`: *"Group 4 ... e.g. Senior secondary certificate (**class XI and XII**); both general and vocational stream, ITI courses..."*<br>• **p. 11**, cl. `4.2(vi)`: *"Recognized schools/colleges for **Classes XI and class XII**;"* |
| **7.** Post Matric Scholarship Scheme (Government Of India) (ST, TDD) | `eligibility.course_levels`, `eligibility.course_types` | `course_levels`: `["UG","PG","Diploma","ITI","PhD"]` → appended `"School"`; `course_types`: `["Professional","Non-Professional","Technical"]` → appended `"School"` | • `6.pdf` (6+ pp.) GR `शिष्यवृ-२०२१/प्र.क्र.१०/का-१२`, **17 Jan 2022**: **p. 2**, cl. `1`; **p. 3**, cl. `2(11)`; **p. 4**, cl. `2(18)`.<br>• **p. 3**, cl. `2(11)`: *"कनिष्ठ, वरिष्ठ व व्यावसायिक अभ्यासक्रम चालविणारे महाविद्यालये..."*<br>• **p. 4**, cl. `2(18)`: *"उच्च माध्यमिक वर्ग / कनिष्ठ महाविद्यालय / महाविद्यालयात प्रवेश..."* (Higher Secondary / Junior College = Class XI & XII). |
| **8.** Tuition Fee & Exam Fee for Tribal Students (Freeship) (ST, TDD) | `eligibility.course_levels`, `eligibility.course_types` | `course_levels`: `["UG","PG","Diploma"]` → appended `"School"`; `course_types`: `["Professional","Technical"]` → appended `"School"` | • `7.pdf` (6+ pp.) GR `शिष्यवृ-२०२१/प्र.क्र.७५/का-१२`, **17 Jan 2022**: **p. 3**, cl. `2(9)`, `2(14)`, `2(17)`; **p. 6**, cl. `5(4)`.<br>• **p. 3**, cl. `2(9)`: *"कनिष्ठ, वरिष्ठ व व्यावसायिक अभ्यासक्रम चालविणारे महाविद्यालये..."*<br>• **p. 3**, cl. `2(14)`: *"उच्च माध्यमिक वर्ग / कनिष्ठ महाविद्यालय / महाविद्यालयात..."* (cl. `5(4)` also covers non-professional degrees, PhD, etc.). |

### Matcher & Frontend Note
- `COURSE_MAP['School-11-12'] = ('School', ('School',), (), None)` already emits `course_level = "School"` and `course_types = ("School",)`. No matcher or route change was required.
- The existing `#elig-course` `School (11th – 12th)` option and `current_class` (`11th`/`12th`) validation already support `School-11-12`; no frontend change was made.
- Prior "School absent from levels" observations in §4 for Schemes **1, 7, and 8** are superseded by this section. The same observation remains open for Schemes **2, 12, 13, 16, 17, 18, 19**.
- Phase 4B.1 (`docs/eligibility-phase4b-2025-gr-verification.md`) records `29.pdf` pp. 1–10 (2025 GR `शिष्यवृत्ती-२०२३/प्र.क्र.८३/शिक्षण`, 20 Jun 2025) as superseding the 1998 Group E basis for Schemes **12, 16, 17**; those remain at **NEEDS OFFICIAL CLARIFICATION** and were not changed here.
