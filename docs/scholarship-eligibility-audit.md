# ScholarSetu scholarship eligibility matching audit

**Audit date:** 2026-12-26  
**Scope:** Read-only review of all 45 records in app/static/data/scholarships.json, the eligibility helper, POST route, student form, and result UI. Scheme comparisons use MahaDBT 1.0 detail pages and the Government Resolutions linked from those pages. No MahaDBT 2.0 criteria were used.

## Executive findings

The matcher does not evaluate the full eligibility data stored in JSON. It checks domicile, caste, religion, gender, mapped course level/type, applicant type, admission type, income, disability, employment, one generic percentage, and gap years. It ignores many conditions represented in JSON and most conditions stated on the official scheme pages: exact course/class/stream, institution and recognition, CAP/PPP route, prior awards, family-child limits, attendance, renewal/failure rules, special relationships, research status, and merit rank/seat limits.

The form loses information before matching. It sends a representative upper value for each income bracket rather than the student's actual certified income, collapses course selections into only a level and broad type, and has no way to enter many scheme-specific facts. This creates false positives and false negatives. The UI labels every returned standard scheme “You are eligible” even when official conditions were not checked.

The data has two official-link errors: record 1 links to the ST Government of India Post-Matric page instead of the SC page, and record 43 links to the DMER minority page instead of the DTE page. Thirty-eight records point only to the generic MahaDBT login URL. Record 44 also points to the generic login URL rather than the DMER detail page.

The generic-login records are 3–11, 13–15, 17–20, 22–41, and 44–45. The remaining seven records have direct links: records 2, 12, 16, 21, and 42 are correct; records 1 and 43 are misdirected as described above.

## Files inspected

- app/static/data/scholarships.json — all 45 records, including eligibility, course constraints, income logic, failure and renewal rules, seat/selection metadata, dependencies, and official links.
- app/utils/__init__.py — check_eligibility helper.
- app/routes/student.py — POST route /student/check_eligibility and course-code mapping.
- app/templates/student_dashboard.html — eligibility form fields and static/dynamic result UI.
- app/static/js/student-eligibility.js — form validation, input mapping, request payload, result labels, and rendering.
- app/models/__init__.py — student model context; the matcher does not use it to obtain additional eligibility facts.

No AGENTS.md was found in the repository file listing. No tests were run; this is an audit, and the requested test cases are recommendations only.

## Application behavior and cross-cutting discrepancies

### What the helper actually checks

The helper checks these JSON fields: domicile; caste category; religion; gender; course level and course type; applicant type (with Student as a wildcard); admission type; income minimum/maximum; a blanket upper limit of ₹8 lakh for any record with income slabs; disability status/percentage; employment (any non-null employment_required forces Unemployed); min_previous_percentage; and max_gap_years.

It does not evaluate specific_courses, allowed_courses, class_levels, eligible_classes, eligible_streams, course_streams, min_percentage_by_stream, percentage_rules, minimum_education, previous_exam, family_constraints, special_categories, special_condition, additional_conditions, renewal_conditions, failure_rules, course_constraints, income_logic, selection_criteria, or seat_quota details. dependent_on and incompatible_with are returned to the UI but do not prevent a match.

Admission matching treats CAP as a subset of any scheme whose JSON lists Regular. This is an unsupported blanket rule: it can admit a CAP applicant to a scheme whose official criteria require a different admission route. Conversely, Institute Level and other distinct routes cannot be supplied by the current form.

### Course mapping and field coverage

The route maps the chosen course to only course_level and course_type. The exact course is discarded before the helper runs. The mapping has no Medical, Science, Agriculture, or Research type. PhD choices are mapped to Technical, Professional, or Non-Professional, never Research. School 11th/12th maps to School with no course type. The helper treats Any as a literal type, so records with course_types containing only Any do not match any mapped course. Records whose only accepted type is Medical, Science, Agriculture, or Research cannot match through that type.

The form requires year of study, but the helper never checks it. It asks only for generic previous-year percentage and cannot identify which previous exam or subject a scheme requires. It also has no fields for actual course/stream/class, institute name/type/recognition, campus state, admission quota/process, PPP status, SSC location/pass status, board rank, family child order/count, registered labour or small-farmer status, parent/guardian income components, other scholarship receipt, prior benefit in the same course, attendance, failure/retry history, course progression, ex-serviceman/freedom-fighter relationship, JRF status, research guide, merit rank, or sanction letter.

The input cannot represent applicant types such as Dependent; the only choices are Day Scholar and Hosteller. The helper requires exact applicant-type membership except where JSON says Student.

### Income, gap, and disability input distortions

- The form maps income brackets to fixed values: below ₹1 lakh → ₹1,00,000; ₹1–2.5 lakh → ₹2,50,000; ₹2.5–6 lakh → ₹6,00,000; ₹6–8 lakh → ₹8,00,000; above ₹8 lakh → ₹99,999,999. A threshold inside a bracket cannot be checked accurately. For example, actual income below ₹75,000 is sent as ₹1,00,000 and fails Eklavya; an applicant exactly at ₹2.5 lakh is treated as eligible for a scheme requiring strictly more than ₹2.5 lakh. Bracket labels do not clearly define inclusive endpoints, and several data slabs overlap or leave inclusivity unspecified.
- The helper uses inclusive comparisons for both minimum and maximum. It cannot express “greater than ₹2.5 lakh” or “less than ₹8 lakh” exactly.
- “2 or More Years Gap” maps to 2. The helper rejects only values greater than a scheme’s maximum. This incorrectly allows a two-year gap where the official rule says no gap of 2 or more.
- If disability is marked Yes and the percentage field is blank, the browser supplies 40%. That silently assumes the statutory minimum and can satisfy a 40% requirement without a user-entered percentage.

### Result presentation

The UI reports “scholarships match your profile.” For selection_type standard it says “You are eligible”; merit and CAP labels are softer, but neither merit ranking nor seat availability is evaluated. The result includes an indicative disclaimer at the bottom, but it does not disclose which conditions were checked or remain unverified. Dependency and incompatibility notices do not change eligibility. Result-card apply actions use the general MahaDBT portal rather than each scheme’s official_link.

## Scheme-by-scheme comparison

Status describes confidence in the comparison: **High** means the 1.0 detail and readable linked GR corroborate material criteria; **Medium** means the public 1.0 detail page was readable but the linked GR could not be independently read or translated fully; **Needs verification** means an important condition, boundary, or linked source could not be verified from accessible official evidence. These are source-confidence labels, not a legal eligibility decision.

### 1. Government Of India Post-Matric Scholarship

**MahaDBT 1.0:** [SC / Neo-Buddhist detail page](https://mahadbt.maharashtra.gov.in/SchemeData/SchemeData?str=E9DDFA703C38E51ACE99921E698B1EE85995B38445F14746E1B0DD7E66FFF88B) · **GR:** [PDF/1.pdf](https://mahadbt.maharashtra.gov.in/PDF/1.pdf)

Official criteria include SC or Neo-Buddhist status, Maharashtra residence, parent/guardian income up to ₹2.5 lakh, and post-matric study. The linked 2023 GR also specifies course/stage, prior qualification, attendance, failure, concurrent-award, and admission restrictions. JSON omits School from course levels, although post-matric classes include XI/XII; several GR conditions are prose or absent from the helper. The stored official_link is wrong: it opens the ST GOI scheme (record 7). **Correction:** point the record to the SC detail URL above, model verified course and GR conditions explicitly, and ask for required stage/exam, attendance, prior award, and admission facts. **Confidence: High** for readable GR criteria; confirm exact course-group handling before implementation.

### 2. Post-Matric Tuition Fee and Examination Fee (Freeship)

**MahaDBT 1.0:** [SC Freeship detail page](https://mahadbt.maharashtra.gov.in/SchemeData/SchemeData?str=E9DDFA703C38E51AE0CB048159E784170A4F3BD768B3A64E4772B0EF7B9990B2) · **GR:** [PDF/2.pdf](https://mahadbt.maharashtra.gov.in/PDF/2.pdf)

The detail page says SC/Neo-Buddhist, Maharashtra residence, parent/guardian income above ₹2.5 lakh, post-matric course, and CAP admission for professional courses. The record stores a minimum of ₹2.5 lakh; inclusive helper comparison admits exactly ₹2.5 lakh, contrary to “above.” Its course levels omit School. The linked 2025 corrigendum describes an institute-level admission pathway for authorized professional-course seats after CAP rounds; the detail page’s CAP wording is narrower, so use the applicable GR/1.0 interpretation instead of assuming every institute-level admission qualifies. The helper ignores one-failure/course-progression rules. **Correction:** represent strict income bounds, exact admission pathway, and course/renewal rules. **Confidence: Medium**; the PDF is text-extractable, but Marathi admission wording needs review.

### 3. Maintenance Allowance for student Studying in professional courses

**MahaDBT 1.0:** [SC maintenance allowance detail page](https://mahadbt.maharashtra.gov.in/SchemeData/SchemeData?str=E9DDFA703C38E51A178A7905AEC2C82CFA6A7ADA9024B0C242EEB3AA7065D22A) · **GR:** [PDF/3.pdf](https://mahadbt.maharashtra.gov.in/PDF/3.pdf)

The page requires an SC professional-course student who is a GOI Post-Matric Scholarship beneficiary, within the stated income limit, and living in a qualifying hostel. JSON records a dependency on scheme 1 and repeats conditions, but dependent_on is not enforced. The form cannot distinguish government, institute-attached, or outside hostel. The GR extraction returned only one line, so its full conditions were not independently verified. **Correction:** enforce the GOI-beneficiary prerequisite and hostel category, and resolve the GR before encoding additional rules. **Confidence: Needs verification** for GR-specific details; page-level criteria are readable.

### 4. Rajarshri Chhatrapati Shahu Maharaj Merit Scholarship

**MahaDBT 1.0:** [SC merit detail page](https://mahadbt.maharashtra.gov.in/SchemeData/SchemeData?str=E9DDFA703C38E51ADF0B5B3136AAAD4C06BEFD7079D45EBAADC7F5BA9DCAA1F3) · **GR:** [PDF/4.pdf](https://mahadbt.maharashtra.gov.in/PDF/4.pdf)

The page says SC students in class 11 or 12, Maharashtra resident, with at least 75% in SSC; there is no income ceiling. JSON has School, classes 11th/12th, 75%, and SSC, but the helper checks only a generic percentage and ignores class_levels and previous_exam. The form’s year is ignored and its percentage prompt says previous year, not SSC. The stored link is generic login. **Correction:** capture current class and SSC percentage as separate facts and enforce class/year. **Confidence: High** (page and linked GR readable).

### 5. Post-Matric Scholarship for persons with disability

**MahaDBT 1.0:** [Disability post-matric detail page](https://mahadbt.maharashtra.gov.in/SchemeData/SchemeData?str=E9DDFA703C38E51ABCC44582035F06CB9B6B2704869FE16E9E8F561A36261D4D) · **GR:** [PDF/5.pdf](https://mahadbt.maharashtra.gov.in/PDF/5.pdf)

The page states minimum 40% disability, Maharashtra domicile, and study in a recognized institution. The record stores the 40% threshold, but a blank form percentage is converted to 40, allowing an unconfirmed threshold match. JSON also contains course completion, repeat-level, employment, distance-study, and medical-PG conditions; failure rules are group-specific. None are enforced. The form does not ask these facts. JSON starts at UG although post-matric may include XI/XII; confirm covered classes from the GR rather than assume. The GR PDF was not text-readable. **Correction:** require an entered/certified disability percentage and add group/course, institution, study-mode, repeat, and completion facts after GR verification. **Confidence: Medium** on page criteria; **Needs verification** on PDF-only details.

### 6. Vocational Training Fee reimbursement for the students belonging to Scheduled Caste category Students

**MahaDBT 1.0:** [SC vocational training detail page](https://mahadbt.maharashtra.gov.in/SchemeData/SchemeData?str=E9DDFA703C38E51A018CC49F7EDF7669263658A643602B20E9A001B39A682B16) · **GR:** [PDF/81.pdf](https://mahadbt.maharashtra.gov.in/PDF/81.pdf)

The official page/GR describes PPP and centralized-admission vocational training reimbursement, approved course/provider, no management quota, attendance/progress requirements, and distinct treatment by SSC status and income. JSON has three income slabs, but the matcher only rejects incomes above ₹8 lakh; it does not test slab conditions or SSC pass/fail. The ₹2.5-lakh endpoint overlaps the first and second slabs, while the source distinguishes an above-₹2.5-lakh band. The form cannot represent SSC result, PPP, provider approval, or prior training benefit. **Correction:** make mutually exclusive, boundary-explicit income branches; request SSC and training/admission/provider facts; enforce attendance, exams, and duplicate-benefit rules. **Confidence: High** (GR text extractable).

### 7. Post Matric Scholarship Scheme (Government Of India)

**MahaDBT 1.0:** [ST GOI Post-Matric detail page](https://mahadbt.maharashtra.gov.in/SchemeData/SchemeData?str=E9DDFA703C38E51A668ED132B54E2162E54C475F826D85C79DA948301E5F7772) · **GR:** [PDF/6.pdf](https://mahadbt.maharashtra.gov.in/PDF/6.pdf)

The page states ST status, family income up to ₹2.5 lakh, minimum 10th pass, and drop/renewal conditions. JSON records these in basic fields or text, but the helper does not evaluate minimum education, two consecutive drops, previous-year pass, or renewal. Its course levels omit School. The GR returned no extractable text, so additional course/institution and benefit details remain unverified. **Correction:** enforce verified education/drop/renewal criteria and confirm eligible course groups from GR. **Confidence: Medium** on page criteria; **Needs verification** on GR additions.

### 8. Tuition Fee & Exam Fee for Tribal Students (Freeship)

**MahaDBT 1.0:** [ST Freeship detail page](https://mahadbt.maharashtra.gov.in/SchemeData/SchemeData?str=E9DDFA703C38E51AE7C10C1B9446574716EB93196C4CB29808753F77C61BEF29) · **GR:** [PDF/7.pdf](https://mahadbt.maharashtra.gov.in/PDF/7.pdf)

The detail page describes ST students above the ₹2.5-lakh income threshold and renewal tied to passing the previous year. JSON uses an inclusive minimum of ₹2.5 lakh, so the boundary is wrong if “above” is strict; coarse income brackets can move applicants across the threshold. The helper does not enforce pass/renewal rules. The linked GR was not text-readable, so precise course/institution scope needs confirmation. **Correction:** encode strict boundary semantics and renewal status only after checking the GR. **Confidence: Medium** for page-level threshold; **Needs verification** for GR-only criteria.

### 9. Vocational Education Fee Reimbursement

**MahaDBT 1.0:** [ST vocational fee detail page](https://mahadbt.maharashtra.gov.in/SchemeData/SchemeData?str=E9DDFA703C38E51A903EC510F2DCBF009D17A0AB763F0C2343B13AF0AB323366) · **GR:** [PDF/8.pdf](https://mahadbt.maharashtra.gov.in/PDF/8.pdf)

The page describes ST vocational/professional course reimbursement, an income threshold above ₹2.5 lakh, and benefit pathways distinguishing SSC pass/fail; benefit text caps the higher-income route at ₹8 lakh. JSON has only a ₹2.5-lakh minimum and no maximum or SSC branch. The helper can match above ₹8 lakh and cannot select the correct pathway. Renewal/pass rules in JSON are ignored. **Correction:** use strict lower and explicit upper boundaries, collect SSC status and exact approved course, and enforce renewal. The linked GR had no extractable text. **Confidence: Medium** for page evidence; **Needs verification** for full GR course scope.

### 10. Vocational Education Maintenance Allowance

**MahaDBT 1.0:** [ST vocational maintenance detail page](https://mahadbt.maharashtra.gov.in/SchemeData/SchemeData?str=E9DDFA703C38E51A150D8D3BD5BBF9E579F0BA8D2D926043D82C17776CB73469) · **GR:** [PDF/9.pdf](https://mahadbt.maharashtra.gov.in/PDF/9.pdf)

The page distinguishes maintenance allowance at/below ₹2.5 lakh from freeship treatment above that threshold, and requires passing/renewal for continued benefits. JSON has a maximum of ₹2.5 lakh plus an income-logic slab beginning at ₹2.5 lakh, creating overlap at the boundary. The helper ignores the slab and renewal rules, so it cannot distinguish the award pathway. **Correction:** make the two income bands mutually exclusive using official inclusivity wording and add previous-year outcome. The linked GR had no extractable text. **Confidence: Medium** for page criteria; **Needs verification** for GR details.

### 11. Vocational Training Fee reimbursement for the students belonging to Scheduled Tribe Category

**MahaDBT 1.0:** [ST vocational training detail page](https://mahadbt.maharashtra.gov.in/SchemeData/SchemeData?str=E9DDFA703C38E51A1CE86EBA1BA63DA13D68304CE1D46C55A5B53B49580C2589) · **GR:** [PDF/82.pdf](https://mahadbt.maharashtra.gov.in/PDF/82.pdf)

Official criteria include ST status, PPP/central admission, approved training, no management quota, family-income/SSC-dependent benefits, and attendance/progress conditions. JSON has a two-child limit and income slabs, but the helper evaluates neither, nor SSC status, PPP, course approval, prior training benefits, or attendance. The ₹2.5-lakh endpoint overlaps. **Correction:** use explicit conditional pathways and collect family count, SSC result, training route/provider, prior benefits, attendance, and exam progress. **Confidence: High** (linked GR text extractable).

### 12. Post Matric Scholarship to VJNT Students

**MahaDBT 1.0:** [VJNT Post-Matric detail page](https://mahadbt.maharashtra.gov.in/SchemeData/SchemeData?str=E9DDFA703C38E51AFD83FFC8C5199983E26D3BE9645241F26E1947ED73B2823D) · **GR:** [PDF/29.pdf](https://mahadbt.maharashtra.gov.in/PDF/29.pdf)

The page describes VJNT, Maharashtra residence, parent/guardian income up to ₹2.5 lakh, approved post-matric course, professional CAP admission, attendance, family-child limit, no simultaneous award, and progression/failure conditions. JSON stores several as text but the helper ignores them; School is absent from levels. The linked GR was inaccessible. **Correction:** enforce only after representing course/attendance/progression, family, other-award and admission facts; confirm details against the GR. **Confidence: Medium** on the page; **Needs verification** for inaccessible GR.

### 13. Tuition Fees and Examination Fees to VJNT Students

**MahaDBT 1.0:** [VJNT tuition-fee detail page](https://mahadbt.maharashtra.gov.in/SchemeData/SchemeData?str=E9DDFA703C38E51AAC3D52BF09BB773555F3C82D946AC992C39B99CA73982F62) · **GR:** [PDF/30.pdf](https://mahadbt.maharashtra.gov.in/PDF/30.pdf)

The page lists government-approved post-matric course/institution conditions, professional and health-course admission routes, agricultural quota conditions, and course/institution exclusions. JSON broadly allows professional/technical courses and has an ₹8-lakh ceiling, but exact income and course branches were not independently established from the inaccessible GR. CAP is checked only through a broad admission field and institution/course details are ignored. **Correction:** verify income and enumerated course/admission/institution scope from an accessible GR copy, then capture exact course and route. **Confidence: Needs verification** for the GR-derived boundary and full scope.

### 14. Payment of Maintenance Allowance to VJNT and SBC Students Studying in Professional Courses and Living in Hostel Attached to Professional Colleges

**MahaDBT 1.0:** [VJNT/SBC professional maintenance detail page](https://mahadbt.maharashtra.gov.in/SchemeData/SchemeData?str=E9DDFA703C38E51ADF6AE1F1FBCD6E5590683EDAFF0DF60958CB2C07261F364B) · **GR:** [PDF/31.pdf](https://mahadbt.maharashtra.gov.in/PDF/31.pdf)

The page requires VJNT/SBC, professional course, eligibility for the related Post-Matric scheme, the stated low-income threshold, and a qualifying hostel arrangement; it distinguishes government hostel admission from attached/private hostel or required non-availability proof. JSON has a broad Hosteller input and dependency on scheme 12, but dependency is not enforced and hostel type/certificate are unavailable. The GR is a scan marked CamScanner and not text-readable. **Correction:** verify precise income and hostel wording, then ask hostel type, admission/availability proof, and linked-scheme beneficiary status. **Confidence: Medium** on page criteria; **Needs verification** on scan-only details.

### 15. Rajarshi Chhatrapati Shahu Maharaj Merit Scholarship for students studying in 11th & 12th standard of VJNT & SBC category

**MahaDBT 1.0:** [VJNT/SBC merit detail page](https://mahadbt.maharashtra.gov.in/SchemeData/SchemeData?str=E9DDFA703C38E51A91E82A5FCFBAAB0483ADB704B47ED161F43EE2545EC67678) · **GR:** [PDF/32.pdf](https://mahadbt.maharashtra.gov.in/PDF/32.pdf)

The page says VJNT/SBC students in 11th/12th, at least 75% in SSC, Maharashtra resident, and no income limit; no academic gap is listed. JSON has class, percentage, and zero-gap fields, but the helper cannot bind percentage to SSC or check class/year. It does check the gap field. GR extraction was garbled Marathi, so exact gap and eligibility wording could not be independently confirmed. **Correction:** collect current class and SSC percentage; verify gap rule from a readable GR. **Confidence: Medium** on page facts; **Needs verification** on GR wording.

### 16. Post Matric Scholarship to OBC Students

**MahaDBT 1.0:** [OBC Post-Matric detail page](https://mahadbt.maharashtra.gov.in/SchemeData/SchemeData?str=E9DDFA703C38E51AB02E984835E89FEFDB316E301CE6A991F41C5D42B01A7D7E) · **GR:** [PDF/29.pdf](https://mahadbt.maharashtra.gov.in/PDF/29.pdf)

The page states OBC status, income up to ₹2.5 lakh, Maharashtra residence, approved post-matric course, CAP for professional admission, attendance, family-child limits, no concurrent award, and progression conditions. JSON represents many as prose, but only caste/income/course type/admission are partly checked; class XI/XII is absent and renewal/family/attendance are not enforced. The linked GR was inaccessible. **Correction:** add class, CAP route, family, award, attendance, and progression facts, and validate against the GR. **Confidence: Medium** on page; **Needs verification** on GR specifics.

### 17. Post Matric Scholarship to SBC Students

**MahaDBT 1.0:** [SBC Post-Matric detail page](https://mahadbt.maharashtra.gov.in/SchemeData/SchemeData?str=E9DDFA703C38E51ABD801C85A5E1070827B2230746448BA9CCB9B577565F338F) · **GR:** [PDF/29.pdf](https://mahadbt.maharashtra.gov.in/PDF/29.pdf)

The page describes SBC status, income up to ₹2.5 lakh, residence, approved post-matric course, professional CAP, attendance, family-child and duplicate-award restrictions, and renewal/progression rules. JSON has several textual conditions, but the matcher ignores them; it also omits School level. The shared linked GR URL was inaccessible. **Correction:** model and collect the required fact groups after GR verification; do not treat broad course-type matching as sufficient. **Confidence: Medium** on page; **Needs verification** on GR additions.

### 18. Tuition Fees and Examination Fees to OBC Students

**MahaDBT 1.0:** [OBC tuition-fee detail page](https://mahadbt.maharashtra.gov.in/SchemeData/SchemeData?str=E9DDFA703C38E51A19A7691F3B40AD4EE0F3DDA5DE324AC54819922BB3D36B63) · **GR:** [PDF/30.pdf](https://mahadbt.maharashtra.gov.in/PDF/30.pdf)

The page covers OBC post-matric tuition/exam benefits with course, institute, and admission-route restrictions; linked policy also has category/benefit changes. JSON uses a broad ₹8-lakh ceiling and professional/technical types; exact course, institution, quota, and admission conditions are not evaluated. The GR was inaccessible, so exact income boundary and current scope of girls’ benefit changes could not be verified. **Correction:** verify boundary and eligible-course/admission matrix against a readable GR, then enforce it. **Confidence: Needs verification** on GR-dependent details; page readable.

### 19. Tuition Fees and Examination Fees to SBC Students

**MahaDBT 1.0:** [SBC tuition-fee detail page](https://mahadbt.maharashtra.gov.in/SchemeData/SchemeData?str=E9DDFA703C38E51A1D7F9196D9D63BED796B8715593324631CD0734AB93952ED) · **GR:** [PDF/30.pdf](https://mahadbt.maharashtra.gov.in/PDF/30.pdf)

The page specifies SBC post-matric and approved-course/institution rules with different admission paths for professional/health/agricultural course groups. JSON has a broad ₹8-lakh ceiling and course types, but the helper ignores exact courses, institution approval, and admission quotas. The GR was inaccessible, so stored income boundary and exact course branches remain unverified. **Correction:** confirm GR thresholds and course matrix, then require exact course and route. **Confidence: Needs verification** for GR-only conditions; page readable.

### 20. Vocational Training Fee reimbursement for the OBC, SEBC, VJNT & SBC Welfare Department students

**MahaDBT 1.0:** [Welfare vocational training detail page](https://mahadbt.maharashtra.gov.in/SchemeData/SchemeData?str=E9DDFA703C38E51A6BF9C803E998CF7698D365C08C21682615495BBF3667A9D0) · **GR:** [PDF/86.pdf](https://mahadbt.maharashtra.gov.in/PDF/86.pdf)

The page describes PPP/central admission, no management quota, listed categories, family-income limit and non-creamy-layer condition, approved provider/course, two-child limit, attendance/exam/progress, and prior-benefit restrictions. JSON stores several as text, but none are enforced; cap_dependent only changes the badge. The form has no NCL, PPP, family count, provider approval, prior training benefit, attendance, or progress input. The GR had no extractable text. **Correction:** verify the GR and model these conditions as explicit fields and branches; do not use CAP availability as a proxy for PPP eligibility. **Confidence: Medium** on page; **Needs verification** on GR detail.

### 21. Post Matric Scholarship to the Girls Belonging to Other Backward Classes taking admission in Professional Courses

**MahaDBT 1.0:** [OBC girls professional Post-Matric detail page](https://mahadbt.maharashtra.gov.in/SchemeData/SchemeData?str=E9DDFA703C38E51A20E2AADEC5FCAFCAA9EF15C9E7BE6DA49EFF8397D1CB5063) · **GR:** [PDF/91.pdf](https://mahadbt.maharashtra.gov.in/PDF/91.pdf)

The page requires OBC girl students, income up to ₹2.5 lakh, Maharashtra residence, professional-course admission through the applicable route, and progression/attendance and family conditions. JSON checks gender, caste, and income, but ignores family, attendance, failure/progression, and exact course/admission. The form has no course-specific or family details. The linked GR was inaccessible; its family wording could not be checked. **Correction:** resolve the family rule from an accessible GR and enforce confirmed progression and admission conditions. **Confidence: Medium** on page; **Needs verification** for GR-only detail.

### 22. Payment of Tuition Fees and Examination Fees to OBC Girls Pursuing Professional Courses

**MahaDBT 1.0:** [OBC girls tuition-fee detail page](https://mahadbt.maharashtra.gov.in/SchemeData/SchemeData?str=E9DDFA703C38E51A861D18FEEFAC4F5F6568CABC51F37B2D8E783259DE953673) · **GR:** [PDF/92.pdf](https://mahadbt.maharashtra.gov.in/PDF/92.pdf)

The scheme page describes OBC girls pursuing eligible professional courses at recognized institutions with specified admission/course rules. JSON has a broad income ceiling and female restriction, but exact eligible course, institute, and route are not checked. The PDF was inaccessible, so exact income boundary and detailed admission/exclusion conditions are not independently verified. **Correction:** confirm these from the GR and add exact course/institution/admission inputs before presenting a match. **Confidence: Needs verification** on inaccessible GR; page-level scope was readable.

### 23. Dr Panjabrao Deshmukh Vastigruh Nirvah Bhatta Yojana (DTE)

**MahaDBT 1.0:** [DTE DPD detail page](https://mahadbt.maharashtra.gov.in/SchemeData/SchemeData?str=E9DDFA703C38E51A3D30C2CB15631E4E31F4E2AFF5E4258B33E89887D583052E) · **GR:** [PDF/25.pdf](https://mahadbt.maharashtra.gov.in/PDF/25.pdf)

The page says Maharashtra domicile, eligible professional/technical diploma, degree or PG course, approved non-deemed/non-private institution, CAP admission, family income up to ₹8 lakh, two-child limit, at least 50% attendance (with a first-semester exception), and no gap of 2 or more years. JSON has a different non-professional ₹1-lakh special case, max_gap_years 2, and broad admission types; the helper accepts exactly two gap years and accepts Regular for a CAP-only condition. It ignores institution, attendance, family size, and bonafide status. **Correction:** split verified course/category branches, reject the 2-year boundary, and collect CAP, institute, attendance and family facts. **Confidence: High** for detail-page criteria; GR text was available but Marathi interpretation deserves bilingual review.

### 24. Rajarshi Chhatrapati Shahu Maharaj Shikshan Shulkh Shishyavrutti Yojna (EBC)

**MahaDBT 1.0:** [DTE EBC detail page](https://mahadbt.maharashtra.gov.in/SchemeData/SchemeData?str=E9DDFA703C38E51A7F4D327BDEB7125DE0BA4AE1C51180C272281017EBEF6F7C) · **GR:** [PDF/24.pdf](https://mahadbt.maharashtra.gov.in/PDF/24.pdf)

The page describes EBC/EWS technical or professional study through CAP, up to ₹8-lakh family income, approved non-deemed/non-private institute, family limit, attendance, and no-gap/course conditions. JSON allows Regular as well as CAP, while helper lets CAP match any Regular record; exact institute, family, other-award and attendance conditions are unchecked. max_gap_years 2 permits exactly two years despite page wording “2 or more.” **Correction:** make eligible course/admission branches explicit, reject two-year boundary if wording applies, and enforce institution/family/attendance. **Confidence: Medium**; detail page readable, GR is large Marathi text and needs bilingual confirmation.

### 25. Education Fee reimbursement for open category students affected due to SEBC and EWS reservation in medical and Dental colleges

**MahaDBT 1.0:** [Open-category medical/dental detail page](https://mahadbt.maharashtra.gov.in/SchemeData/SchemeData?str=E9DDFA703C38E51A4B35AA6BF0E14F175519B3FFB55DBFB0420845CFD04D6FA5) · **GR:** [PDF/85.pdf](https://mahadbt.maharashtra.gov.in/PDF/85.pdf)

The page is specific to affected Open-category medical/dental admissions, CAP, and listed institution/course circumstances; it states no gap of 2 or more years and a limited selection/benefit cohort. JSON has specific-course/Medical-like constraints and a two-year maximum, but route cannot emit Medical and exact courses are ignored. The helper accepts two years and does not check institution or CAP/management admission. **Correction:** expose exact course, institution and route; use strict 2+ gap exclusion; confirm benefit cohort limit from GR. **Confidence: Medium** for page rules; GR was extractable but largely Marathi, so exact interpretation of benefit limits needs review.

### 26. Dr Panjabrao Deshmukh Hostel Maintenance Allowance

**MahaDBT 1.0:** [DMER hostel maintenance detail page](https://mahadbt.maharashtra.gov.in/SchemeData/SchemeData?str=E9DDFA703C38E51A154AF155ACB2A8B2FDDAB7A49A24E2B13EFE22C60B340852) · **GR:** [PDF/34.pdf](https://mahadbt.maharashtra.gov.in/PDF/34.pdf)

The page lists medical/health course groups and approved institution types, income up to ₹8 lakh, and a higher allowance branch for parents meeting specified farmer/labour status. JSON lists exact course names under allowed_courses, but helper ignores that list; it accepts broad types, and route never outputs Medical. The form cannot capture parent status or institution type. The GR was inaccessible. **Correction:** add exact course, institution, hostel and parent-status inputs, and verify admission details from GR. **Confidence: Medium** on page-level rules; **Needs verification** on GR-specific branches.

### 27. Rajarshri Chhatrapati Shahu Maharaj Fee Reimbursement Scheme

**MahaDBT 1.0:** [RCSM medical fee detail page](https://mahadbt.maharashtra.gov.in/SchemeData/SchemeData?str=E9DDFA703C38E51A85D4A975C5D5142BC657258E23D57FBDAD7167545F0B41EF) · **GR:** [PDF/33.pdf](https://mahadbt.maharashtra.gov.in/PDF/33.pdf)

The page lists specific medical courses and category/income rules, including income strictly below ₹8 lakh. JSON uses max ₹800,000, and helper accepts exactly ₹8 lakh. It ignores exact course lists; route’s Medical type is unsupported, though broader Professional type can produce false positives. The linked GR is primarily Marathi in extraction. **Correction:** use exact course list, strict income comparison, and applicable admission/category condition. **Confidence: Medium** on portal boundary; GR retrieved but precise Marathi conditions need review.

### 28. Reimbursement of tuition fee and examination fee for girls under Rajarshri Chhatrapati Shahu Maharaj Tuition Fee Scholarship Scheme

**MahaDBT 1.0:** [RCSM girls fee detail page](https://mahadbt.maharashtra.gov.in/SchemeData/SchemeData?str=E9DDFA703C38E51A8813422C6527A70BC8F386DEBD6292C54D5D3E063C32F598) · **GR:** [PDF/90.pdf](https://mahadbt.maharashtra.gov.in/PDF/90.pdf)

The page describes listed medical courses and EBC/Open benefit scope with income below ₹8 lakh. The title and record make this a girls’ scheme, but public detail bullets do not fully establish every gender/admission branch; the GR was inaccessible. JSON uses inclusive max ₹8 lakh and a Medical type the route never emits; helper ignores exact courses. **Correction:** confirm gender/admission scope in a readable GR, use strict boundary if “below” is confirmed, and map exact courses. **Confidence: Needs verification** for GR-dependent conditions; page scope is readable.

### 29. Assistance to Meritorious Students Scholarship - Junior Level

**MahaDBT 1.0:** [AMS Junior detail page](https://mahadbt.maharashtra.gov.in/SchemeData/SchemeData?str=E9DDFA703C38E51AE6CC3420B0C53DCEB5F351B3D2A9E2CDC4ABAD8058B38786) · **GR:** [PDF/13.pdf](https://mahadbt.maharashtra.gov.in/PDF/13.pdf)

The page requires class 11/12 and a qualifying top rank in the board examination; renewal has a percentage and next-class condition, with DHE sanction. JSON stores class and merit text, but course_types Any never matches, School type is null, and helper ignores class, rank, renewal and sanction. **Correction:** accept the school-level application, collect SSC/HSC rank and current class, and enforce renewal percentage/promotion and sanction. **Confidence: High** on page evidence; linked GR text extractable.

### 30. Education Concession to the Children of Ex-Servicemen

**MahaDBT 1.0:** [Ex-servicemen concession detail page](https://mahadbt.maharashtra.gov.in/SchemeData/SchemeData?str=E9DDFA703C38E51A7909EC2FB46546FC0ADC6852AEB8D3556C79D437D47E3A55) · **GR:** [PDF/15.pdf](https://mahadbt.maharashtra.gov.in/PDF/15.pdf)

The page requires the specified relationship to an ex-serviceman, a qualifying government/aided institution, Maharashtra study/residence conditions, and a DSSA certificate. JSON puts relationship/institution conditions in special text and sets applicant type to Dependent. The form has no relationship or institution field, and helper cannot match Dependent from Day Scholar/Hosteller choices. **Correction:** add relationship, certificate, institution type and study-location fields and evaluate verified conditions. **Confidence: High** (page and GR text available).

### 31. Eklavya Scholarship

**MahaDBT 1.0:** [Eklavya detail page](https://mahadbt.maharashtra.gov.in/SchemeData/SchemeData?str=E9DDFA703C38E51A1655B141877065672B6A562E1EC5891E6D5A884AC6702F5D) · **GR:** [PDF/16.pdf](https://mahadbt.maharashtra.gov.in/PDF/16.pdf)

The page requires postgraduate admission, income up to ₹75,000, stream-specific graduation marks (Arts/Commerce/Law at least 60%; Science at least 70%), Maharashtra study/residence conditions, and no part/full-time employment. JSON stores stream thresholds and unemployed requirement, but helper ignores min_percentage_by_stream; its single percentage input is not tied to graduation. The income form sends ₹1 lakh for every below-₹1-lakh applicant, so no true income below ₹75,000 can pass the ceiling. **Correction:** collect actual annual income and qualifying graduation stream/marks, current PG admission, study location and employment. **Confidence: High** on detail page; linked GR text extractable.

### 32. State Government Open Merit Scholarship

**MahaDBT 1.0:** [Open Merit detail page](https://mahadbt.maharashtra.gov.in/SchemeData/SchemeData?str=E9DDFA703C38E51AED33CA69606C0CC2EF25388FB8EC7046E5E9B1E993657CEB) · **GR:** [PDF/17.pdf](https://mahadbt.maharashtra.gov.in/PDF/17.pdf)

The page states Maharashtra residence/study, at least 60% in HSC, and eligible Arts/Commerce/Science/Law course groups with merit selection. JSON uses course_types Any and eligible_streams; Any fails literally and streams are ignored. The generic percentage is not tied to HSC. **Correction:** map allowed stream/course groups, require HSC score and Maharashtra study, and represent merit/selection limits as conditional rather than guaranteed eligibility. **Confidence: High** (detail and GR text available).

### 33. Scholarship to Meritorious Students possessing Mathematics / Physics

**MahaDBT 1.0:** [Mathematics/Physics merit detail page](https://mahadbt.maharashtra.gov.in/SchemeData/SchemeData?str=E9DDFA703C38E51AE50D4D8851DF49C43E0ED43F316413C64DC359D08045E4DB) · **GR:** [PDF/18.pdf](https://mahadbt.maharashtra.gov.in/PDF/18.pdf)

The page requires Maharashtra study/residence, HSC Science, at least 60% overall and more than 60% separately in Mathematics and Physics, and merit selection. JSON has type Science and one 60% minimum; route cannot emit Science and helper does not enforce subject marks or HSC identity. JSON’s no-other-scholarship note was not visible in detail criteria and needs GR verification before treating as official. **Correction:** add Science stream and separate HSC subject marks; verify any duplicate-award rule from GR. **Confidence: Medium**; page readable, GR extraction available.

### 34. Government Vidyaniketan Scholarship

**MahaDBT 1.0:** [Government Vidyaniketan detail page](https://mahadbt.maharashtra.gov.in/SchemeData/SchemeData?str=E9DDFA703C38E51A63C8EB5C6B8591A03ACAAA73B08A2E9A0140E826A54AE104) · **GR:** [PDF/19.pdf](https://mahadbt.maharashtra.gov.in/PDF/19.pdf)

The page requires 60% in 10th and passing 10th from a State Government Vidyaniketan; it describes a limited merit allocation. JSON records school type and 60% but helper ignores special_condition, so it cannot check school identity or entitlement card. course_types Any prevents all matches. It does not bind percentage to SSC. **Correction:** handle this school-level scheme explicitly, capture Vidyaniketan/SSC proof and mark, and show seat selection as conditional. The entitlement-card requirement in JSON was not visible on public detail and needs GR confirmation. **Confidence: Medium**; page and GR available, card condition needs verification.

### 35. State Government Daxshina Adhichatra Scholarship

**MahaDBT 1.0:** [Daxshina Adhichatra detail page](https://mahadbt.maharashtra.gov.in/SchemeData/SchemeData?str=E9DDFA703C38E51A9D67A04BA966CE9B96F78E67437811F5BC8073C49AE8C141) · **GR:** [PDF/20.pdf](https://mahadbt.maharashtra.gov.in/PDF/20.pdf)

The page describes a graduate applicant studying in listed government colleges/universities in Maharashtra and a limited merit allocation. JSON requires 60% and enumerates institutions, but public detail does not state a 60% threshold. Helper ignores the institution list and literal Any course type rejects matches. **Correction:** do not enforce the JSON 60% until verified in GR; capture current/previous institution and validate the approved list; support the correct course level. **Confidence: Medium** on institution/graduate scope; **Needs verification** for 60% threshold.

### 36. Government Research Adhichatra

**MahaDBT 1.0:** [Research Adhichatra detail page](https://mahadbt.maharashtra.gov.in/SchemeData/SchemeData?str=E9DDFA703C38E51AF8D6D26D8FA7FEBA8680F51C3601BE8CE372CCCB64746C38) · **GR:** [PDF/21.pdf](https://mahadbt.maharashtra.gov.in/PDF/21.pdf)

The page describes postgraduate-level marks (listed criteria include 60% with exceptions), Maharashtra residence, designated science institutions/universities, and limited institutional allocation. JSON has percentage exceptions, allowed institutions, PhD/research guide conditions and a merit allocation, but matcher ignores them. Route types cannot emit Research and form has no postgraduate marks, institution or guide field. **Correction:** verify exception thresholds and approved institution/guide list from GR, then collect PG and research details. **Confidence: Medium**; public page readable, GR text extractable but exception language needs review.

### 37. Education Concession to the Children Freedom Fighter

**MahaDBT 1.0:** [Freedom-fighter concession detail page](https://mahadbt.maharashtra.gov.in/SchemeData/SchemeData?str=E9DDFA703C38E51A0C88CA9F14E2BAB30E38CD07F22F76EE9DCCA97D78964A4C) · **GR:** [PDF/22.pdf](https://mahadbt.maharashtra.gov.in/PDF/22.pdf)

The page specifies eligible relation (son/daughter/wife/widow), Maharashtra domicile/study, and proof of freedom-fighter status. JSON contains relationship as special condition and after-12th text, but neither is checked and the form has no relationship/certificate input. Exact covered course set should be confirmed from GR rather than inferred from broad UG/PG types. **Correction:** collect relation and certificate details and validate course/study-location scope from GR. **Confidence: High** on relationship and domicile page criteria; **Medium** on course scope.

### 38. Jawaharlal Nehru University Scholarship

**MahaDBT 1.0:** [JNU Scholarship detail page](https://mahadbt.maharashtra.gov.in/SchemeData/SchemeData?str=E9DDFA703C38E51AAB02274CF2CA0B03BE063BF30732AFD192E705F070148D56) · **GR:** [PDF/23.pdf](https://mahadbt.maharashtra.gov.in/PDF/23.pdf)

The page requires a Maharashtra student studying at JNU and pursuing JRF; criteria indicate one selection by JNU. JSON stores JNU/JRF as special conditions and a one-seat merit limit, but none are enforced. Route maps no course to Research, and form has no institution or JRF field. **Correction:** add institution and JRF status, ensure the correct course path, and present one-seat selection as conditional. **Confidence: High** (page and linked GR text available).

### 39. Assistance to Meritorious Students Scholarship - Senior Level

**MahaDBT 1.0:** [AMS Senior detail page](https://mahadbt.maharashtra.gov.in/SchemeData/SchemeData?str=E9DDFA703C38E51A081772910D526AF0EDDF60A95235BCA1E7C80233A30F725A) · **GR:** [PDF/13.pdf](https://mahadbt.maharashtra.gov.in/PDF/13.pdf)

The page requires a top-ranking HSC student admitted after 12th; renewal requires the stated percentage and progression, and the page permits eligible Maharashtra students studying outside the state. JSON stores rank/admission/renewal text, but helper ignores it; Any course type causes false negatives. The form has no rank or DHE sanction input, and generic percentage is not tied to HSC/renewal. **Correction:** accept the relevant UG path and check HSC rank, admission, renewal percentage/promotion, and sanction. **Confidence: High** (page and GR text available).

### 40. Dr. Panjabrao Deshmukh Vasatigruh Nirvah Bhatta Yojna (DHE)

**MahaDBT 1.0:** [DHE DPD detail page](https://mahadbt.maharashtra.gov.in/SchemeData/SchemeData?str=E9DDFA703C38E51A1FA3AA7E67D54CF402FD88D88C64949C41EC3238C8545A71) · **GR:** [PDF/13.pdf](https://mahadbt.maharashtra.gov.in/PDF/13.pdf)

The page has different branches: professional students may qualify by registered-labour/small-farmer status or income up to ₹8 lakh; non-professional students have a ₹1-lakh income rule. It also states hosteller, family, approved-course, attendance/attempt, no-other-maintenance-benefit, and gap conditions. JSON only has an ₹8-lakh maximum and Professional/Technical types, so it omits non-professional branch and income alternatives. The helper ignores special status, family, hostel details and other benefit; max_gap_years 2 allows exactly two. **Correction:** implement verified conditional income branches and collect status, course, hostel and family/benefit facts; clarify gap boundary. **Confidence: Medium**; page readable, linked combined GR needs careful interpretation.

### 41. Rajarshi Chhatrapati Shahu Maharaj Shikshan Shulkh Shishyavrutti Scheme

**MahaDBT 1.0:** [DHE RCSM tuition-fee detail page](https://mahadbt.maharashtra.gov.in/SchemeData/SchemeData?str=E9DDFA703C38E51AAA86467549C6E0CFFDFD61E992C8610ED352EC9DEF886C9CD) · **GR:** [PDF/12.pdf](https://mahadbt.maharashtra.gov.in/PDF/12.pdf)

The page describes Maharashtra and eligible border-area residents, income up to ₹8 lakh, General/SEBC and course-specific admission routes, recognized institutions, family limit, no duplicate scholarship, full-time study, exam-attempt and gap conditions. JSON’s broad Regular/CAP admission and Professional/Non-Professional types do not express course-specific route rules. Helper ignores family, recognition, attendance/attempt, mode and other-award conditions; it permits a two-year gap where page wording says no gap of 2 or more. **Correction:** make exact course/admission/institution branches and strict gap semantics explicit; collect family, mode, exam and award facts. **Confidence: Medium**; detail page readable; large linked Marathi GR needs bilingual review.

### 42. State Minority Scholarship Part II (DHE)

**MahaDBT 1.0:** [Minority Part II detail page](https://mahadbt.maharashtra.gov.in/SchemeData/SchemeData?str=E9DDFA703C38E51A0D73B666D1DADFB476AD7228CCFCCECE862BCF76CF63E6DB) · **GR:** [PDF/14.pdf](https://mahadbt.maharashtra.gov.in/PDF/14.pdf)

The page describes eligible minority communities, Maharashtra study/domicile, and specified graduation/PG course groups. JSON lists six religions, ₹8-lakh income and Arts/Commerce/Science/Law/Education streams, plus 2,000 fresh applicants. Helper ignores streams and quota/selection cap; it cannot identify fresh vs renewal. The linked GR was inaccessible, so exact income, group/stream mapping and current quota details require confirmation. **Correction:** verify GR and collect stream, fresh/renewal and selection data; show a seat-limited result as conditional. **Confidence: Medium** on readable page criteria; **Needs verification** for PDF-only scope.

### 43. Scholarship for students of minority communities pursuing Higher and Professional courses (DTE)

**MahaDBT 1.0:** [DTE minority detail page](https://mahadbt.maharashtra.gov.in/SchemeData/SchemeData?str=E9DDFA703C38E51A2C489D8FEE1DE79D3D179EC97AB141825125A9561892EF10) · **GR:** [PDF/26.pdf](https://mahadbt.maharashtra.gov.in/PDF/26.pdf)

The page/GR describes listed minority communities, Indian nationality/Maharashtra domicile, SSC passed in Maharashtra, bonafide recognized professional/technical study, allowed CAP or Institute Level route, and no concurrent scholarship/stipend. JSON has the listed communities and admission types, but official_link is wrong: it points to the DMER page for record 44. The form cannot select Institute Level or verify SSC location/institution/other award. The ₹8-lakh JSON ceiling was not established by public eligibility text reviewed and needs GR confirmation. **Correction:** fix link, verify income condition, add SSC location, exact course, route, recognition and duplicate-award inputs. **Confidence: Medium**; page and GR available, but GR is mostly Marathi and income needs confirmation.

### 44. Scholarship for students of minority communities pursuing Higher and Professional courses (DMER)

**MahaDBT 1.0:** [DMER minority detail page](https://mahadbt.maharashtra.gov.in/SchemeData/SchemeData?str=E9DDFA703C38E51A3DED9E25855FB26766A86AA048E5C167661433728284252E) · **GR:** [PDF/35.pdf](https://mahadbt.maharashtra.gov.in/PDF/35.pdf)

The page lists specific health/medical courses affiliated to MUHS or equivalent, income up to ₹8 lakh, minority eligibility and competitive/HSC admission conditions. JSON has an allowed-course list, but helper ignores it; it also accepts broad Professional courses, creating false positives, while route cannot produce Medical. JSON adds 30% girls reservation and outside-state-document conditions; these were not all established from visible page text and should be checked in GR before enforcement. The stored URL is generic login. **Correction:** use exact course list, map medical types, collect admission/affiliation and residence evidence, fix detail link, and distinguish eligibility from reservation. **Confidence: Medium**; GR text extractable.

### 45. Scholarship for students of minority communities pursuing Higher and Professional courses of MCAER Department

**MahaDBT 1.0:** [MCAER minority detail page](https://mahadbt.maharashtra.gov.in/SchemeData/SchemeData?str=E9DDFA703C38E51A14D02B3B9D1B4C86EFDF20E447AB42D8B9E7FDA684F6DF59) · **GR:** [PDF/88.pdf](https://mahadbt.maharashtra.gov.in/PDF/88.pdf)

The page states minority/nationality/domicile and SSC-in-Maharashtra requirements, bonafide recognized professional/technical study, CAP or Institute Level admission and no concurrent scholarship/stipend. JSON has Agriculture/Professional types, ₹8-lakh ceiling and two-child/no-other-award text, but income and child rules were not established from visible criteria and should be verified from GR. The helper ignores exact course, institute, admission, SSC location, family and duplicate-award conditions. **Correction:** confirm income/family/course matrix from GR, then collect and evaluate those facts. **Confidence: Medium** on page criteria; **Needs verification** for GR-only details.

## Official evidence that could not be fully verified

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

## Recommended correction order

1. Replace bracket-derived income proxy with exact rupee amount and represent inclusive/exclusive boundaries explicitly. Make conditional slabs mutually exclusive and tie them to required prior-exam/status inputs.
2. Carry exact course code, stream, class/current year, previous qualifying exam, and institute/admission facts through the route. Avoid broad type-only matching for course-limited schemes.
3. Evaluate every verified condition in the data model, including family, special category, progression/failure, prior award, attendance, institution, admission route and renewal rules. Do not assume a listed prose condition is enforced.
4. Separate “passes criteria checked” from merit ranking, seat quota, CAP seat availability, and final official approval. Show unevaluated conditions and evidence requests instead of an unconditional eligibility badge.
5. Repair record 1 and 43 links and replace generic login links with correct 1.0 detail links for remaining records. Keep links versioned to cited 1.0 sources.
6. Mark unresolved conditions as requiring official verification in data and avoid using them to include or exclude an applicant until the source is resolved.

## Test cases needed

These are recommended test cases. They were not implemented or run.

### Matcher boundary and missing-condition cases

- Income exactly at, one rupee below, and one rupee above each documented threshold: ₹75,000; ₹1 lakh; ₹2.5 lakh; ₹6 lakh; ₹8 lakh. Include strict “above,” strict “below,” and inclusive “up to” schemes.
- Every income bracket with actual values on both sides of a scheme threshold; confirm no bracket representative changes the answer.
- Every income-slab scheme for each valid condition combination (including SSC pass/fail), overlapping endpoint and over-ceiling amount.
- Gap values 0, 1, 2 and 3 for schemes stating no gap of 2 or more, and for genuinely inclusive maximum-gap rules.
- Disability required with Yes and blank percentage, 39%, 40%, 41%, and No; blank must not silently become 40%.
- Every supported course code against each course-level/type constraint, plus School, Medical, Science, Agriculture, Research and Any cases; test exact allowed-course and excluded-course behavior.
- Required class and previous exam: SSC vs HSC vs previous-year mark; percentage exactly at and just below threshold, including separate stream and subject thresholds.
- Admission routes Regular, CAP, Institute Level, PPP, management quota, and scheme-specific health/agriculture routes; verify CAP is not interchangeable without source support.
- Applicant types Student, Day Scholar, Hosteller, and Dependent; verify hostel type where applicable.
- Family-child limits at the allowed count and one above; dependent scheme prerequisites; concurrent scholarship/stipend; prior same-course/training benefit.
- Renewal/failure cases: first and repeated failure, group-specific disability failure rules, promotion, attendance, exam attempt, course change and completion.
- Institution eligibility: recognized vs unrecognized, government/aided/private/deemed, approved course/provider, Maharashtra vs outside-Maharashtra study, and border-area cases where listed.
- Special status and evidence: registered labour, small farmer, ex-serviceman relation/certificate, freedom-fighter relation/certificate, disability certificate, JRF, research guide and DHE sanction.
- Merit and quota outcomes: eligible profile with rank inside/outside selection cutoff; seat-limited and CAP-dependent output must not imply final award.

### Route, UI, and data integrity cases

- Verify every one of the 45 scheme_id values is included in audit data and every official link opens the same scheme name as its JSON record.
- Missing optional inputs must not be defaulted to a qualifying value; missing required scheme-specific input should yield “not enough information,” not a positive eligibility result.
- Confirm the form displays exact income semantics and collects the fields needed by each scheme; test validation and POST payload for every field.
- Confirm result labels distinguish checked criteria from unverified/selection conditions; standard must not mean final official eligibility.
- Confirm dependent_on and incompatible_with alter results only according to verified rules and are not merely decorative notices.
- Confirm result links use corrected scheme-specific 1.0 URLs and generic login links are flagged.

