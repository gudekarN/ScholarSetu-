// ─────────────────────────────────────────
// student-eligibility.js — Eligibility Checker (Phase 11 frontend)
// ─────────────────────────────────────────

// ── Helpers ───────────────────────────────────────────────────────────────────

function escHtml(str) {
    if (str == null) return '';
    return String(str)
        .replace(/&/g, '&amp;')
        .replace(/</g, '&lt;')
        .replace(/>/g, '&gt;')
        .replace(/"/g, '&quot;');
}
const eligCsrfMeta = document.querySelector('meta[name="csrf-token"]');
const eligCsrfToken = eligCsrfMeta ? eligCsrfMeta.getAttribute('content') : '';

function val(id) {
    const el = document.getElementById(id);
    return el ? el.value : '';
}

const DERIVED_STREAM_COURSES = new Set([
    'UG-LLB', 'UG-BEd', 'UG-BA', 'UG-BCom', 'UG-BSc',
    'PG-LLM', 'PG-MA', 'PG-MCom', 'PG-MSc',
]);

const PG_GRADUATION_RULE_COURSES = new Set([
    'PG-MD-MS', 'PG-MSc-Nursing', 'PG-LLM', 'PG-Other-Prof',
    'PG-MA', 'PG-MCom', 'PG-MSc', 'PG-Other-NonProf',
]);

function getAcademicFieldVisibility(courseCode, explicitStream) {
    const code = String(courseCode || '').trim();
    const isSchool = code === 'School-11-12';
    const isUG = code.startsWith('UG-');
    const isPG = code.startsWith('PG-');
    const showStream = (isUG || isPG) && !DERIVED_STREAM_COURSES.has(code);
    const showHscScienceSubjects = code === 'UG-BSc' || (code === 'UG-Other-NonProf' && explicitStream === 'Science');
    const showGraduation = PG_GRADUATION_RULE_COURSES.has(code);

    return {
        currentClass: isSchool,
        year: Boolean(code) && !isSchool,
        stream: showStream,
        sscPct: isSchool || isUG,
        hscPct: isUG,
        hscStream: showHscScienceSubjects,
        hscMath: showHscScienceSubjects,
        hscPhysics: showHscScienceSubjects,
        gradStream: showGraduation,
        gradPct: showGraduation,
    };
}

function getSpecialEligibilityFieldVisibility(courseCode) {
    const code = String(courseCode || '').trim();
    const isUG = code.startsWith('UG-');
    const isPG = code.startsWith('PG-');
    const isDiploma = code.startsWith('Diploma-');
    return {
        isDependent: isUG || isPG || isDiploma,
        admissionExamType: isUG || isPG,
    };
}

function getFreedomFighterRelationVisibility(courseCode) {
    const code = String(courseCode || '').trim();
    return code.startsWith('UG-') || code.startsWith('PG-');
}

function setFieldVisible(wrapId, visible) {
    const el = document.getElementById(wrapId);
    if (el) el.style.display = visible ? '' : 'none';
}

function updateAcademicFieldVisibility() {
    const courseCode = val('elig-course');
    const vis = getAcademicFieldVisibility(courseCode, val('elig-stream'));
    const specialVis = getSpecialEligibilityFieldVisibility(courseCode);
    setFieldVisible('elig-class-wrap', vis.currentClass);
    setFieldVisible('elig-year-wrap', vis.year || !courseCode);
    setFieldVisible('elig-stream-wrap', vis.stream);
    setFieldVisible('elig-ssc-pct-wrap', vis.sscPct);
    setFieldVisible('elig-hsc-pct-wrap', vis.hscPct);
    setFieldVisible('elig-hsc-stream-wrap', vis.hscStream);
    setFieldVisible('elig-hsc-math-wrap', vis.hscMath);
    setFieldVisible('elig-hsc-physics-wrap', vis.hscPhysics);
    setFieldVisible('elig-grad-stream-wrap', vis.gradStream);
    setFieldVisible('elig-grad-pct-wrap', vis.gradPct);
    setFieldVisible('elig-dependent-wrap', specialVis.isDependent);
    setFieldVisible('elig-freedom-fighter-relation-wrap', getFreedomFighterRelationVisibility(courseCode));
    setFieldVisible('elig-admission-exam-wrap', specialVis.admissionExamType);
}

function parseOptionalPercentageInput(id, label) {
    const raw = val(id).trim();
    if (raw === '') return { value: null, error: null };
    if (!/^\d+(?:\.\d+)?$/.test(raw)) {
        return { value: null, error: `${label} must be a valid number between 0 and 100.` };
    }
    const parsed = Number(raw);
    if (!Number.isFinite(parsed) || parsed < 0 || parsed > 100) {
        return { value: null, error: `${label} must be between 0 and 100.` };
    }
    return { value: parsed, error: null };
}

// ── TASK 1 — Collect form fields & POST ───────────────────────────────────────

async function runEligibilityCheck(e) {
    e.preventDefault();

    const courseCode = val('elig-course');
    const explicitStreamRaw = val('elig-stream').trim();
    const vis = getAcademicFieldVisibility(courseCode, explicitStreamRaw);

    // Full required-field validation
    const required = {
        'elig-domicile':   'Domicile',
        'elig-caste':      'Caste Category',
        'elig-religion':   'Religion',
        'elig-gender':     'Gender',
        'elig-income':     'Annual Family Income',
        'elig-employment': 'Employment Status',
        'elig-course':     'Course',
        'elig-admission':  'Admission Type',
        'elig-applicant':  'Applicant Type',
    };
    if (!vis.currentClass) {
        required['elig-year'] = 'Year of Study';
    }
    const missing = [];
    for (const [id, label] of Object.entries(required)) {
        if (!val(id)) missing.push(label);
    }
    if (missing.length) {
        const btn = document.getElementById('elig-submit-btn');
        if (btn) { btn.style.animation = 'none'; btn.offsetHeight; btn.style.animation = 'shake .4s ease'; }
        showEligToast('Please fill in: ' + missing.join(', '));
        return;
    }

    // Exact annual family income in whole rupees (no bracket proxy)
    const incomeRaw = val('elig-income').trim();
    // Application-level whole-rupee input validation limit (NOT an official MahaDBT eligibility threshold).
    const MAX_ANNUAL_INCOME = 100000000;
    if (!/^\d+$/.test(incomeRaw)) {
        const btn = document.getElementById('elig-submit-btn');
        if (btn) { btn.style.animation = 'none'; btn.offsetHeight; btn.style.animation = 'shake .4s ease'; }
        document.getElementById('elig-income')?.focus();
        showEligToast('Enter a valid non-negative annual income in whole rupees (no decimals or commas).');
        return;
    }
    const incomeInt = Number(incomeRaw);
    if (!Number.isSafeInteger(incomeInt) || incomeInt < 0 || incomeInt > MAX_ANNUAL_INCOME) {
        const btn = document.getElementById('elig-submit-btn');
        if (btn) { btn.style.animation = 'none'; btn.offsetHeight; btn.style.animation = 'shake .4s ease'; }
        document.getElementById('elig-income')?.focus();
        showEligToast('Form input limit: enter an annual income between ₹0 and ₹10,00,00,000 (not a scholarship threshold).');
        return;
    }

    // Optional SSC status for official SSC-conditioned income slabs
    const sscStatusRaw = val('elig-ssc-status').trim();
    const sscStatus = (sscStatusRaw === 'Pass' || sscStatusRaw === 'Fail') ? sscStatusRaw : null;

    // Optional academic fields — only validate & send when relevant to selected course
    const optionalPctFields = [
        ['ssc_percentage', vis.sscPct, 'elig-ssc-percent', 'SSC percentage'],
        ['hsc_percentage', vis.hscPct, 'elig-hsc-percent', 'HSC percentage'],
        ['hsc_math_percentage', vis.hscMath, 'elig-hsc-math', 'HSC Mathematics percentage'],
        ['hsc_physics_percentage', vis.hscPhysics, 'elig-hsc-physics', 'HSC Physics percentage'],
        ['graduation_percentage', vis.gradPct, 'elig-grad-percent', 'Graduation percentage'],
    ];
    const parsedAcademicPcts = {};
    for (const [payloadKey, isVisible, inputId, label] of optionalPctFields) {
        if (!isVisible) {
            parsedAcademicPcts[payloadKey] = null;
            continue;
        }
        const { value, error } = parseOptionalPercentageInput(inputId, label);
        if (error) {
            const btn = document.getElementById('elig-submit-btn');
            if (btn) { btn.style.animation = 'none'; btn.offsetHeight; btn.style.animation = 'shake .4s ease'; }
            document.getElementById(inputId)?.focus();
            showEligToast(error);
            return;
        }
        parsedAcademicPcts[payloadKey] = value;
    }

    const yearRaw = vis.year ? val('elig-year').trim() : '';
    const yearVal = yearRaw === '' ? null : parseInt(yearRaw, 10);
    const currentClassVal = vis.currentClass ? (val('elig-class').trim() || null) : null;
    const streamVal = vis.stream ? (explicitStreamRaw || null) : null;
    const hscStreamVal = vis.hscStream ? (val('elig-hsc-stream').trim() || null) : null;
    const gradStreamVal = vis.gradStream ? (val('elig-grad-stream').trim() || null) : null;

    const specialVis = getSpecialEligibilityFieldVisibility(courseCode);
    const dependentRaw = specialVis.isDependent ? val('elig-dependent').trim() : '';
    const isDependentVal = dependentRaw === 'yes' ? true : (dependentRaw === 'no' ? false : null);
    const freedomFighterRelationVal = getFreedomFighterRelationVisibility(courseCode)
        ? (val('elig-freedom-fighter-relation').trim() || null)
        : null;
    const admissionExamVal = specialVis.admissionExamType ? (val('elig-admission-exam').trim() || null) : null;

    // Previous year percentage — validate optional 0–100 finite number, null if blank
    const { value: percentVal, error: percentError } = parseOptionalPercentageInput(
        'elig-percent', 'Previous year percentage'
    );
    if (percentError) {
        const btn = document.getElementById('elig-submit-btn');
        if (btn) { btn.style.animation = 'none'; btn.offsetHeight; btn.style.animation = 'shake .4s ease'; }
        document.getElementById('elig-percent')?.focus();
        showEligToast(percentError);
        return;
    }

    // Gap years — null if blank (never silently default to 0); 3plus maps to 3 (> all current max_gap_years <= 2)
    const gapMap = { 'none': 0, '1': 1, '2': 2, '3plus': 3 };
    const gapRaw = val('elig-gap');
    const gapInt = Object.prototype.hasOwnProperty.call(gapMap, gapRaw) ? gapMap[gapRaw] : null;

    // Disability + exact percentage — never silently default blank percentage to 40
    const disabilityRaw = val('elig-disability').trim();
    const disabilityYes = (disabilityRaw === 'yes');
    const disabilityVal = disabilityYes ? true : (disabilityRaw === 'no' ? false : null);
    let disPct = disabilityYes ? null : (disabilityVal === false ? 0 : null);
    if (disabilityYes) {
        const { value: parsedDisPct, error: disPctError } = parseOptionalPercentageInput(
            'elig-disability-percent', 'Disability percentage'
        );
        if (disPctError) {
            const btn = document.getElementById('elig-submit-btn');
            if (btn) { btn.style.animation = 'none'; btn.offsetHeight; btn.style.animation = 'shake .4s ease'; }
            document.getElementById('elig-disability-percent')?.focus();
            showEligToast(disPctError);
            return;
        }
        disPct = parsedDisPct;
    }

    const payload = {
        domicile:               val('elig-domicile') === 'mh' ? 'Maharashtra' : 'Outside Maharashtra',
        caste:                  val('elig-caste'),
        religion:               val('elig-religion'),
        gender:                 val('elig-gender'),
        income:                 incomeInt,
        ssc_status:             sscStatus,
        employment_status:      val('elig-employment'),
        course:                 courseCode,
        admission_type:         val('elig-admission'),
        admission_exam_type:    admissionExamVal,
        year:                   Number.isInteger(yearVal) ? yearVal : null,
        current_class:          currentClassVal,
        stream:                 streamVal,
        percentage:             percentVal,
        ssc_percentage:         parsedAcademicPcts.ssc_percentage,
        hsc_percentage:         parsedAcademicPcts.hsc_percentage,
        hsc_stream:             hscStreamVal,
        hsc_math_percentage:    parsedAcademicPcts.hsc_math_percentage,
        hsc_physics_percentage: parsedAcademicPcts.hsc_physics_percentage,
        graduation_stream:      gradStreamVal,
        graduation_percentage:  parsedAcademicPcts.graduation_percentage,
        gap_years:              gapInt,
        applicant_type:         val('elig-applicant') === 'DayScholar' ? 'Day Scholar' : val('elig-applicant'),
        is_dependent:           isDependentVal,
        freedom_fighter_relation: freedomFighterRelationVal,
        disability:             disabilityVal,
        disability_percentage:  disPct,
    };

    const submitBtn = document.getElementById('elig-submit-btn');
    if (submitBtn) { submitBtn.disabled = true; submitBtn.textContent = 'Checking…'; }

    try {
        const resp = await fetch('/student/check_eligibility', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json', 'X-CSRFToken': eligCsrfToken },
            body: JSON.stringify(payload),
        });
        let data = null;
        try { data = await resp.json(); } catch (_) { data = null; }
        if (!resp.ok || !data || !data.success) {
            renderError(data && data.message ? data.message : null);
            return;
        }
        renderResults(data);
    } catch (err) {
        renderError();
    } finally {
        if (submitBtn) {
            submitBtn.disabled = false;
            submitBtn.innerHTML = `<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round"><circle cx="11" cy="11" r="8"/><line x1="21" y1="21" x2="16.65" y2="16.65"/></svg> Check My Eligibility →`;
        }
    }
}

// ── TASK 2-4 — Render results ──────────────────────────────────────────────────

const ELIGIBILITY_STATUS_GROUPS = [
    {
        key: 'passes_verified_rules',
        title: 'Passes Verified Rules',
        subtitle: 'All automatically checked rules passed.',
        accent: '#22c55e',
        bg: 'rgba(34,197,94,.08)',
        border: 'rgba(34,197,94,.3)',
        text: '#166534',
        collapsedByDefault: false,
    },
    {
        key: 'needs_student_information',
        title: 'Needs Student Information',
        subtitle: 'Additional student details are needed to finish checking these schemes.',
        accent: '#3b82f6',
        bg: 'rgba(59,130,246,.08)',
        border: 'rgba(59,130,246,.3)',
        text: '#1d4ed8',
        collapsedByDefault: false,
    },
    {
        key: 'needs_official_verification',
        title: 'Needs Official Verification',
        subtitle: 'Checked rules passed, but one or more conditions require official verification.',
        accent: '#d97706',
        bg: 'rgba(217,119,6,.08)',
        border: 'rgba(217,119,6,.3)',
        text: '#92400e',
        collapsedByDefault: false,
    },
    {
        key: 'fails_verified_rule',
        title: 'Fails Verified Rules',
        subtitle: 'One or more verified eligibility rules did not match your submitted profile.',
        accent: '#dc2626',
        bg: 'rgba(220,38,38,.07)',
        border: 'rgba(220,38,38,.28)',
        text: '#991b1b',
        collapsedByDefault: true,
    },
];

const ELIGIBILITY_STATUS_KEYS = new Set(ELIGIBILITY_STATUS_GROUPS.map(g => g.key));

function deduplicateSchemes(rawSchemes) {
    const seenIds = new Set();
    const result = [];
    rawSchemes.forEach(s => {
        if (!s || typeof s !== 'object') return;
        const id = s.scheme_id;
        if (id != null) {
            if (seenIds.has(id)) return;
            seenIds.add(id);
        }
        result.push(s);
    });
    return result;
}

function groupSchemesByStatus(schemes) {
    const groups = {};
    ELIGIBILITY_STATUS_GROUPS.forEach(g => { groups[g.key] = []; });
    schemes.forEach(s => {
        const statusKey = ELIGIBILITY_STATUS_KEYS.has(s.match_status)
            ? s.match_status
            : 'needs_official_verification';
        groups[statusKey].push(s);
    });
    return groups;
}

function resolveStatusCounts(groups, summary) {
    const hasValidSummary = summary && typeof summary === 'object'
        && ELIGIBILITY_STATUS_GROUPS.every(g => Number.isInteger(summary[g.key]) && summary[g.key] >= 0);
    const useSummary = hasValidSummary &&
        ELIGIBILITY_STATUS_GROUPS.every(g => summary[g.key] === groups[g.key].length);

    const counts = {};
    ELIGIBILITY_STATUS_GROUPS.forEach(g => {
        counts[g.key] = useSummary ? summary[g.key] : groups[g.key].length;
    });
    return counts;
}

function clearIncompatibilityBanners() {
    document.querySelectorAll('.incompat-banner').forEach(el => el.remove());
}

function buildStatusSummaryHtml(total, counts) {
    const noun = `scholarship${total !== 1 ? 's' : ''}`;
    let headingText;
    if (counts.needs_official_verification > 0) {
        headingText = `${total} ${noun} checked — official verification required for ${counts.needs_official_verification}`;
    } else if (counts.needs_student_information > 0) {
        headingText = `${total} ${noun} checked — additional student information required for ${counts.needs_student_information}`;
    } else if (counts.passes_verified_rules > 0) {
        headingText = `${counts.passes_verified_rules} of ${total} ${noun} pass checked rules`;
    } else {
        headingText = `${total} ${noun} checked`;
    }

    const pills = ELIGIBILITY_STATUS_GROUPS.map(g => `
        <span class="elig-status-pill elig-status-pill-${g.key}" data-status-count="${g.key}" style="
            background:${g.bg}; border:1px solid ${g.border}; color:${g.text};">
            ${escHtml(g.title)}: <strong style="color:${g.text};">${counts[g.key]}</strong>
        </span>`).join('');

    return `
        <div class="elig-results-heading">${escHtml(headingText)}</div>
        <div class="elig-status-summary">
            ${pills}
        </div>`;
}

function buildStatusGroupHtml(groupMeta, items, count, schemeMap) {
    const openAttr = groupMeta.collapsedByDefault ? '' : ' open';
    const expandHint = groupMeta.collapsedByDefault
        ? `<span style="font-size:12px; font-weight:600; color:${groupMeta.text}; opacity:.85; margin-left:auto;">Click to expand</span>`
        : '';
    const bodyHtml = items.length > 0
        ? items.map(scheme => buildSchemeCard(scheme, schemeMap)).join('')
        : `<div class="elig-group-empty" style="font-size:13px; color:#6b7280; padding:10px 4px;">No scholarships in this group.</div>`;

    return `
    <details class="elig-status-group elig-status-group-${groupMeta.key}" data-status-group="${groupMeta.key}"${openAttr} style="
        margin-bottom:16px; border:1.5px solid ${groupMeta.border}; border-left:5px solid ${groupMeta.accent};
        border-radius:12px; background:${groupMeta.bg}; overflow:hidden;">
        <summary style="
            list-style:none; cursor:pointer; padding:14px 18px;
            display:flex; align-items:center; flex-wrap:wrap; gap:10px;">
            <span style="font-size:15px; font-weight:800; color:${groupMeta.text};">${escHtml(groupMeta.title)}</span>
            <span data-group-count="${groupMeta.key}" style="
                display:inline-flex; align-items:center; justify-content:center;
                min-width:24px; height:22px; padding:0 8px; border-radius:999px;
                background:${groupMeta.accent}; color:#ffffff; font-size:12px; font-weight:700;">${count}</span>
            <span style="font-size:12.5px; color:#4b5563;">${escHtml(groupMeta.subtitle)}</span>
            ${expandHint}
        </summary>
        <div class="elig-status-group-body" style="padding:14px 16px 4px; background:#ffffff; border-top:1px solid ${groupMeta.border};">
            ${bodyHtml}
        </div>
    </details>`;
}

function renderResults(data) {
    const stack = document.getElementById('elig-cards-stack');
    const countEl = document.getElementById('elig-results-count');

    if (!data || !data.success) {
        renderError();
        return;
    }

    const rawSchemes = Array.isArray(data.match_results)
        ? data.match_results
        : (Array.isArray(data.eligible_schemes) ? data.eligible_schemes : []);
    const allSchemes = deduplicateSchemes(rawSchemes);
    const groups = groupSchemesByStatus(allSchemes);
    const counts = resolveStatusCounts(groups, data.match_status_summary);

    // Update count heading and 4-status summary pills
    if (countEl) {
        countEl.innerHTML = buildStatusSummaryHtml(allSchemes.length, counts);
    }

    // Clear existing banners and cards before rendering new results
    clearIncompatibilityBanners();
    if (stack) stack.innerHTML = '';

    // TASK 4 — Empty state
    if (allSchemes.length === 0) {
        if (stack) {
            stack.innerHTML = `<div class="elig-empty-state" style="
                text-align:center; padding:40px 20px; color:var(--text-light);
                font-size:15px; line-height:1.7;">
                <div style="font-size:36px; margin-bottom:12px;">🔍</div>
                <div>No scholarship results were returned.</div>
                <div style="margin-top:4px; font-size:13px;">Try adjusting your inputs — e.g. exact annual income or course selection — and check again.</div>
            </div>`;
        }
        showResultsPanel();
        return;
    }

    // Build scheme ID lookup map across all evaluated schemes for dependency notices
    const schemeMap = {};
    allSchemes.forEach(s => {
        if (s && s.scheme_id != null) {
            schemeMap[s.scheme_id] = s;
        }
    });

    // TASK 3 — Incompatibility banners (non-failed schemes only)
    const nonFailedSchemes = allSchemes.filter(s => s.match_status !== 'fails_verified_rule');
    const banners = buildIncompatibilityBanners(nonFailedSchemes);
    if (stack && banners) {
        stack.insertAdjacentHTML('beforebegin', banners);
    }

    // Render all four status groups
    if (stack) {
        const groupsHtml = ELIGIBILITY_STATUS_GROUPS
            .map(g => buildStatusGroupHtml(g, groups[g.key], counts[g.key], schemeMap))
            .join('');
        stack.insertAdjacentHTML('beforeend', groupsHtml);
    }

    showResultsPanel();
}

function showResultsPanel() {
    document.getElementById('elig-form-card').style.display = 'none';
    const resultsEl = document.getElementById('elig-results');
    if (resultsEl) {
        resultsEl.classList.add('visible');
        setTimeout(() => resultsEl.scrollIntoView({ behavior: 'smooth', block: 'start' }), 80);
    }
}

function renderError(msg) {
    const stack = document.getElementById('elig-cards-stack');
    const countEl = document.getElementById('elig-results-count');

    clearIncompatibilityBanners();
    if (countEl) {
        countEl.innerHTML = `<div class="elig-results-heading">Unable to check eligibility</div>`;
    }
    if (stack) {
        stack.innerHTML = `<div class="elig-error-state" role="alert" style="
            text-align:center; padding:40px 20px; color:var(--text-light);
            font-size:15px; line-height:1.7;">
            <div style="font-size:36px; margin-bottom:12px;">⚠️</div>
            <div>${escHtml(msg || 'Something went wrong. Please try again.')}</div>
        </div>`;
    }
    showResultsPanel();
}

// ── SECTION A — Badge based on match_status (with selection_type note) ────────

function buildBadge(selectionType, matchStatus, matchStatusLabel) {
    const selectionNote = selectionType === 'merit_based'
        ? ' · merit/ranking selection'
        : selectionType === 'cap_dependent'
            ? ' · CAP seat dependent'
            : '';

    if (matchStatus === 'needs_official_verification') {
        const label = matchStatusLabel || 'Needs official verification';
        return `<span class="result-badge badge-needs-verification" style="background:rgba(217,119,6,.12); color:#92400e; border-color:rgba(217,119,6,.35);">⚠️ ${escHtml(label + selectionNote)}</span>`;
    }
    if (matchStatus === 'needs_student_information') {
        const label = matchStatusLabel || 'Needs student information';
        return `<span class="result-badge badge-needs-student-info" style="background:rgba(37,99,235,.10); color:#1d4ed8; border-color:rgba(37,99,235,.3);">ℹ️ ${escHtml(label + selectionNote)}</span>`;
    }
    if (matchStatus === 'fails_verified_rule') {
        const label = matchStatusLabel || 'Fails a verified rule';
        return `<span class="result-badge badge-fails-verified" style="background:rgba(220,38,38,.09); color:#991b1b; border-color:rgba(220,38,38,.3);">❌ ${escHtml(label)}</span>`;
    }
    if (matchStatus === 'passes_verified_rules') {
        const label = matchStatusLabel || 'Passes verified rules';
        return `<span class="result-badge badge-passes-verified" style="background:rgba(22,163,74,.12); color:#166534; border-color:rgba(22,163,74,.3);">✅ ${escHtml(label + selectionNote)}</span>`;
    }

    return `<span class="result-badge badge-needs-verification" style="background:rgba(217,119,6,.12); color:#92400e; border-color:rgba(217,119,6,.35);">⚠️ ${escHtml('Needs official verification' + selectionNote)}</span>`;
}

function formatMissingStudentInfo(key) {
    const labels = {
        domicile: 'Maharashtra domicile status',
        caste: 'Caste / social category',
        religion: 'Religion',
        gender: 'Gender',
        course_level: 'Course level (from selected course)',
        course_code: 'Exact course selection',
        course_type: 'Course type (from selected course)',
        current_class: 'Current class (e.g., 11th / 12th)',
        stream: 'Current course stream',
        applicant_type: 'Applicant type (Day Scholar / Hosteller)',
        is_dependent: 'Dependent status (e.g., Ex-Servicemen dependent)',
        freedom_fighter_relation: 'Freedom Fighter relationship (Son / Daughter / Wife / Widow / None)',
        admission_type: 'Admission process (Regular / CAP)',
        admission_exam_type: 'Entrance / merit admission basis (CET / NEET / Merit)',
        income: 'Annual family income (in ₹)',
        ssc_status: 'SSC Pass / Fail status',
        disability: 'Disability status (Yes / No)',
        disability_percentage: 'Disability percentage',
        employment_status: 'Employment status',
        ssc_percentage: 'SSC percentage',
        hsc_percentage: 'HSC percentage',
        graduation_percentage: 'Graduation percentage',
        percentage: 'Previous year percentage',
        graduation_stream: 'Graduation stream',
        hsc_math_percentage: 'HSC Mathematics percentage',
        hsc_physics_percentage: 'HSC Physics percentage',
        gap_years: 'Gap years',
    };
    const cleaned = String(key == null ? '' : key).trim();
    if (cleaned && Object.prototype.hasOwnProperty.call(labels, cleaned)) {
        return labels[cleaned];
    }
    if (!cleaned) {
        return 'Additional information required (requires verification)';
    }
    return `Additional information required: ${cleaned.replace(/_/g, ' ')} (requires verification)`;
}

function buildMissingStudentInfo(fields) {
    if (!Array.isArray(fields) || fields.length === 0) return '';
    const uniqueFields = [];
    const seen = new Set();
    fields.forEach(item => {
        if (typeof item !== 'string') return;
        const cleaned = item.trim();
        if (!cleaned || seen.has(cleaned)) return;
        seen.add(cleaned);
        uniqueFields.push(cleaned);
    });
    if (uniqueFields.length === 0) return '';
    const items = uniqueFields
        .map(f => `<li style="font-size:12.5px; margin-bottom:2px; color:#1e3a8a;">${escHtml(formatMissingStudentInfo(f))}</li>`)
        .join('');
    return `<div class="missing-info-block" style="margin:10px 0; padding:10px 12px; background:rgba(59,130,246,.08); border:1.5px solid rgba(59,130,246,.3); border-left:4px solid #3b82f6; border-radius:8px;">
        <div style="font-size:11.5px; font-weight:700; color:#1d4ed8; text-transform:uppercase; letter-spacing:.05em; margin-bottom:5px;">ℹ️ Missing Student Information (update form to check)</div>
        <ul style="margin:0; padding-left:18px;">${items}</ul>
    </div>`;
}

function formatFailedRule(key) {
    const labels = {
        domicile: 'Domicile does not meet the scheme requirement',
        caste_categories: 'Caste / social category is not eligible',
        religion: 'Religion does not meet the scheme requirement',
        gender: 'Gender does not meet the scheme requirement',
        course_levels: 'Selected course level is not eligible',
        specific_courses: 'Selected exact course is not in the scheme\'s listed courses',
        allowed_courses: 'Selected course is not in the scheme\'s allowed course list',
        course_types: 'Selected course type is not eligible',
        class_levels: 'Selected class does not match eligible class levels',
        eligible_classes: 'Selected class is not eligible',
        eligible_streams: 'Selected stream is not eligible',
        course_streams: 'Selected course stream is not eligible',
        eligible_directorates: 'Course directorate does not match the scheme\'s governing directorate',
        applicant_types: 'Applicant / dependent status does not meet the scheme requirement',
        freedom_fighter_relation: 'Applicant is not the Son, Daughter, Wife or Widow of a Freedom Fighter',
        admission_types: 'Admission process or entrance/merit basis does not meet the scheme requirement',
        income_criteria: 'Annual family income is outside the verified limit',
        income_slabs: 'Income and SSC status do not match any verified income slab',
        disability_required: 'Scheme requires an eligible disability status',
        minimum_disability_percentage: 'Disability percentage is below the verified minimum',
        employment_required: 'Employment status does not meet the scheme requirement',
        min_previous_percentage: 'Previous qualifying exam percentage is below the verified minimum',
        min_percentage_by_stream: 'Graduation percentage does not meet the required threshold for the selected graduation stream',
        subject_min_percentages: 'Required subject percentage threshold was not met',
        max_gap_years: 'Gap years exceed the scheme\'s verified limit',
    };
    const cleaned = String(key == null ? '' : key).trim();
    if (cleaned && Object.prototype.hasOwnProperty.call(labels, cleaned)) {
        return labels[cleaned];
    }
    if (!cleaned) {
        return 'Verified rule did not match (explanation requires manual verification)';
    }
    return `Verified rule "${cleaned.replace(/_/g, ' ')}" did not match (explanation requires manual verification)`;
}

function buildFailedVerifiedRules(rules) {
    if (!Array.isArray(rules) || rules.length === 0) return '';
    const uniqueRules = [];
    const seen = new Set();
    rules.forEach(item => {
        if (typeof item !== 'string') return;
        const cleaned = item.trim();
        if (!cleaned || seen.has(cleaned)) return;
        seen.add(cleaned);
        uniqueRules.push(cleaned);
    });
    if (uniqueRules.length === 0) return '';
    const items = uniqueRules
        .map(r => `<li style="font-size:12.5px; margin-bottom:2px; color:#7f1d1d;">${escHtml(formatFailedRule(r))}</li>`)
        .join('');
    return `<div class="failed-rules-block" style="margin:10px 0; padding:10px 12px; background:rgba(220,38,38,.07); border:1.5px solid rgba(220,38,38,.28); border-left:4px solid #dc2626; border-radius:8px;">
        <div style="font-size:11.5px; font-weight:700; color:#991b1b; text-transform:uppercase; letter-spacing:.05em; margin-bottom:5px;">❌ Verified Rules Not Met</div>
        <ul style="margin:0; padding-left:18px;">${items}</ul>
    </div>`;
}

function formatIncomeBound(amount, op, boundType) {
    if (typeof amount !== 'number' || !Number.isFinite(amount) || amount < 0) {
        return '';
    }
    const formattedAmount = `₹${amount.toLocaleString('en-IN')}`;
    const rawOp = op == null ? '' : String(op).trim().toLowerCase();

    if (boundType === 'min') {
        const effectiveOp = rawOp || 'gte';
        if (effectiveOp === 'gt') return `Above ${formattedAmount}`;
        if (effectiveOp === 'gte') return `${formattedAmount} or more`;
        return '';
    }
    if (boundType === 'max') {
        const effectiveOp = rawOp || 'lte';
        if (effectiveOp === 'lt') return `Below ${formattedAmount}`;
        if (effectiveOp === 'lte') return `Up to ${formattedAmount}`;
        return '';
    }
    return '';
}

function buildMatchedIncomeSlab(slab) {
    if (!slab || typeof slab !== 'object' || Array.isArray(slab)) return '';

    const hasMin = slab.min !== null && slab.min !== undefined;
    const hasMax = slab.max !== null && slab.max !== undefined;
    const minPart = hasMin ? formatIncomeBound(slab.min, slab.min_op, 'min') : '';
    const maxPart = hasMax ? formatIncomeBound(slab.max, slab.max_op, 'max') : '';
    const hasInvalidBound = (hasMin && !minPart) || (hasMax && !maxPart);

    let rangeText = '';
    if (!hasInvalidBound) {
        if (minPart && maxPart) {
            rangeText = `${minPart} and ${maxPart.charAt(0).toLowerCase()}${maxPart.slice(1)}`;
        } else if (minPart) {
            rangeText = minPart;
        } else if (maxPart) {
            rangeText = maxPart;
        }
    }

    const rawCondition = typeof slab.condition === 'string' ? slab.condition.trim() : '';
    const rawSsc = typeof slab.ssc_status === 'string' ? slab.ssc_status.trim() : '';
    const sscLabel = rawSsc ? (/^ssc\b/i.test(rawSsc) ? rawSsc : `SSC ${rawSsc}`) : '';
    const normCond = rawCondition.toLowerCase().replace(/\s+/g, ' ');
    const normSsc = sscLabel.toLowerCase().replace(/\s+/g, ' ');
    const showSeparateSsc = Boolean(rawCondition && sscLabel && normCond !== normSsc);
    const conditionText = rawCondition || sscLabel;
    const benefitText = typeof slab.benefit === 'string' ? slab.benefit.trim() : '';

    if (!rangeText && !conditionText && !showSeparateSsc && !benefitText) return '';

    const rows = [];
    if (conditionText) {
        rows.push(`<div style="font-size:12.5px; margin-bottom:2px; color:#064e3b;"><strong>Condition:</strong> ${escHtml(conditionText)}</div>`);
    }
    if (showSeparateSsc) {
        rows.push(`<div style="font-size:12.5px; margin-bottom:2px; color:#064e3b;"><strong>SSC status:</strong> ${escHtml(sscLabel)}</div>`);
    }
    if (rangeText) {
        rows.push(`<div style="font-size:12.5px; margin-bottom:2px; color:#064e3b;"><strong>Income range:</strong> ${escHtml(rangeText)}</div>`);
    }
    if (benefitText) {
        rows.push(`<div style="font-size:12.5px; color:#064e3b;"><strong>Slab benefit:</strong> ${escHtml(benefitText)}</div>`);
    }

    return `<div class="matched-income-slab-block" style="margin:10px 0; padding:10px 12px; background:rgba(16,185,129,.08); border:1.5px solid rgba(16,185,129,.3); border-left:4px solid #10b981; border-radius:8px;">
        <div style="font-size:11.5px; font-weight:700; color:#065f46; text-transform:uppercase; letter-spacing:.05em; margin-bottom:5px;">Matched Income Slab</div>
        ${rows.join('')}
    </div>`;
}

function formatUnverifiedCondition(key) {
    const labels = {
        additional_conditions: 'Additional official conditions',
        minimum_education: 'Minimum education requirement',
        special_condition: 'Special eligibility condition',
        special_categories: 'Special category requirement',
        course_streams: 'Eligible course stream',
        eligible_streams: 'Eligible stream',
        eligible_classes: 'Eligible class',
        class_levels: 'Class level',
        course_levels: 'Eligible course level / track (needs official verification)',
        course_types: 'Eligible course category / type (needs official verification)',
        eligible_directorates: 'Governing directorate / institution authority (needs official verification)',
        allowed_courses: 'Allowed course list',
        specific_courses: 'Specific course requirement',
        previous_exam: 'Previous qualifying exam',
        min_previous_percentage: 'Minimum previous exam percentage (needs official verification)',
        min_percentage_by_stream: 'Stream-specific minimum percentage',
        subject_min_percentages: 'Subject-wise minimum percentage (needs official verification)',
        hsc_stream: 'HSC qualifying stream (collected for reference, not independently verified)',
        percentage_rules: 'Percentage rules',
        family_constraints: 'Family / child limit',
        renewal_conditions: 'Renewal conditions',
        selection_criteria: 'Selection / merit criteria',
        income_definition: 'Official income definition',
        income_criteria: 'Income threshold (needs official verification)',
        income_slabs: 'Income slab rules (needs official verification)',
        income_upper_cap_and_ssc_branch: 'Upper income cap and SSC branch (needs official verification)',
        non_professional_income_branch: 'Conditional non-professional income branch (needs official verification)',
        nationality: 'Nationality requirement',
        freedom_fighter_1965_broader_scope: 'Freedom Fighter 1965 broader beneficiary scope (self, adopted/step children, grandchildren)',
        freedom_fighter_1965_income_limit: 'Freedom Fighter 1965 income limit (Rs 300/month)',
        freedom_fighter_1990_goa_liberation_extension: 'Goa Liberation movement extension',
    };
    const cleaned = String(key == null ? '' : key).trim();
    if (cleaned && Object.prototype.hasOwnProperty.call(labels, cleaned)) {
        return labels[cleaned];
    }
    if (!cleaned) {
        return 'Additional condition (requires official verification)';
    }
    const humanized = cleaned
        .replace(/_/g, ' ')
        .replace(/\b\w/g, l => l.toUpperCase());
    return `${humanized} (requires official verification)`;
}

function buildUnverifiedConditions(conditions) {
    if (!Array.isArray(conditions) || conditions.length === 0) return '';
    const items = conditions
        .map(c => `<li style="font-size:12.5px; margin-bottom:2px; color:#78350f;">${escHtml(formatUnverifiedCondition(c))}</li>`)
        .join('');
    return `<div class="unverified-conditions-block" style="margin:10px 0; padding:10px 12px; background:rgba(217,119,6,.08); border:1.5px solid rgba(217,119,6,.3); border-left:4px solid #d97706; border-radius:8px;">
        <div style="font-size:11.5px; font-weight:700; color:#92400e; text-transform:uppercase; letter-spacing:.05em; margin-bottom:5px;">⚠️ Needs Official Verification (not checked automatically)</div>
        <ul style="margin:0; padding-left:18px;">${items}</ul>
    </div>`;
}

// ── SECTION C — Benefits summary ──────────────────────────────────────────────

function buildBenefitsSummary(benefits) {

    if (!benefits) return '';
    const type = benefits.type || '';
    const parts = [];

    // Per-type main content
    switch (type) {
        case 'maintenance_and_fees':
        case 'post_matric_scholarship':
            parts.push(buildFeesCovered(benefits.fees_covered));
            parts.push(buildMaintenanceAllowance(benefits.maintenance_allowance));
            break;
        case 'fee_reimbursement':
            parts.push(buildFeesCovered(benefits.fees_covered));
            break;
        case 'maintenance_allowance':
            parts.push(buildMaintenanceAllowance(benefits.maintenance_allowance));
            break;
        case 'merit_scholarship': {
            const amt = benefits.monthly_scholarship || benefits.annual_amount;
            if (amt != null) {
                parts.push(`<div class="benefit-row"><span class="benefit-label">Amount:</span>
                    <span class="benefit-val">₹${amt.toLocaleString('en-IN')}${benefits.monthly_scholarship ? '/month' : '/year'}</span></div>`);
            }
            break;
        }
        case 'fixed_monthly_scholarship': {
            const monthly = benefits.amount_per_month;
            const months = benefits.duration_months_per_year;
            if (monthly != null) {
                parts.push(`<div class="benefit-row"><span class="benefit-label">Monthly:</span>
                    <span class="benefit-val">₹${monthly.toLocaleString('en-IN')}/month${months ? ` × ${months} months/year` : ''}</span></div>`);
            }
            break;
        }
        case 'formula_based_scholarship':
            parts.push(buildSpecialConditionsList(benefits.special_conditions, 'Benefit Formula'));
            break;
        case 'full_concession':
            parts.push(buildFeesCovered(benefits.fees_covered, 'Full fee concession applicable'));
            break;
        case 'partial_freeship':
            parts.push(buildFeesCovered(benefits.fees_covered, 'Partial fee coverage — amount depends on income slab'));
            break;
    }

    // Always: note if non-empty
    if (benefits.note && benefits.note.trim()) {
        parts.push(`<div class="benefit-note" style="margin-top:6px; font-size:12.5px; color:var(--text-primary); font-style:italic;">${escHtml(benefits.note)}</div>`);
    }

    // Always: special_conditions if non-empty (except formula_based which already showed them)
    if (type !== 'formula_based_scholarship') {
        parts.push(buildSpecialConditionsList(benefits.special_conditions));
    }

    const inner = parts.filter(Boolean).join('');
    if (!inner) return '';
    return `<div class="result-benefits-block" style="margin:10px 0; padding:10px 12px; background:linear-gradient(135deg,#fffdf9 0%,#fef9f0 100%); border-radius:8px; border:1.5px solid #f0e6d3;">
        <div class="benefit-type-label" style="font-size:11px; font-weight:600; text-transform:uppercase; letter-spacing:.06em; color:#c47c2f; margin-bottom:6px;">Benefits</div>
        ${inner}
    </div>`;
}

function buildFeesCovered(list, overrideLabel) {
    if (overrideLabel) {
        return `<div class="benefit-row"><span class="benefit-label">Fees:</span> <span class="benefit-val">${escHtml(overrideLabel)}</span></div>`;
    }
    if (!list || list.length === 0) return '';
    const items = list.map(f => `<span class="fee-pill" style="display:inline-block; background:linear-gradient(135deg,#fff7ed,#fef3c7); color:#92400e; border:1px solid #fcd34d; font-weight:600; border-radius:4px; padding:1px 7px; font-size:11.5px; margin:2px 3px 2px 0;">${escHtml(f)}</span>`).join('');
    return `<div class="benefit-row" style="margin-bottom:4px;"><span class="benefit-label" style="font-size:12px; color:var(--text-primary);">Fees covered: </span>${items}</div>`;
}

function buildMaintenanceAllowance(ma) {
    if (!ma || typeof ma !== 'object') return '';
    const rows = [];
    Object.entries(ma).forEach(([key, val]) => {
        if (val && typeof val === 'object') {
            const sub = Object.entries(val).map(([k, v]) => `${k}: ₹${v}`).join(' · ');
            rows.push(`<div class="benefit-row" style="font-size:12px;"><span style="color:var(--text-primary); text-transform:capitalize;">${escHtml(key.replace(/_/g, ' '))}:</span> <span>${escHtml(sub)}</span></div>`);
        } else if (val != null) {
            rows.push(`<div class="benefit-row" style="font-size:12px;"><span style="color:var(--text-primary); text-transform:capitalize;">${escHtml(key.replace(/_/g, ' '))}:</span> <span>₹${val}</span></div>`);
        }
    });
    if (!rows.length) return '';
    return `<div style="margin-top:4px;"><div style="font-size:11.5px; color:var(--text-primary); margin-bottom:3px;">Maintenance Allowance:</div>${rows.join('')}</div>`;
}

function formatConditionText(c) {
    if (!c) return '';
    // Convert "key: {'subkey': 'value'}" to "Key: subkey — value"
    return c
        .replace(/:\s*\{([^}]+)\}/g, (match, inner) => {
            const parts = inner
                .split(',')
                .map(p => p.replace(/['"]/g, '').trim())
                .map(p => p.replace(':', ' —'))
                .join(', ');
            return ': ' + parts;
        })
        .replace(/[{}'"\[\]]/g, '')
        .replace(/_/g, ' ')
        .replace(/\b\w/g, l => l.toUpperCase());
}

function buildSpecialConditionsList(list, heading) {
    if (!list || list.length === 0) return '';
    const items = list.map(c => `<li style="font-size:12.5px; margin-bottom:3px; color:var(--text-primary);">${escHtml(formatConditionText(c))}</li>`).join('');
    return `<div style="margin-top:6px;">${heading ? `<div style="font-size:11.5px; font-weight:600; margin-bottom:4px; color:var(--text-primary);">${escHtml(heading)}:</div>` : ''}<ul style="margin:0; padding-left:16px;">${items}</ul></div>`;
}

// ── SECTION D — Seat quota notice ─────────────────────────────────────────────

function buildSeatQuota(seat_quota) {
    if (!seat_quota) return '';
    const notices = [];
    if (seat_quota.is_seat_limited) {
        const seats = seat_quota.total_seats || seat_quota.district_limit || '?';
        notices.push(`⚠️ Limited seats — ${seats} seats available`);
    }
    if (seat_quota.cap_dependent) {
        notices.push(`🔵 Requires CAP seat allocation in this category`);
    }
    if (seat_quota.female_reservation != null) {
        notices.push(`${seat_quota.female_reservation} seats reserved for female students`);
    }
    if (!notices.length) return '';
    const rows = notices.map(n => `<div style="font-size:12.5px; margin-bottom:3px;">${escHtml(n)}</div>`).join('');
    return `<div class="seat-quota-block" style="margin:8px 0; padding:8px 12px; background:rgba(59,130,246,.08); border:1px solid rgba(59,130,246,.2); border-radius:7px;">${rows}</div>`;
}

// ── SECTION E — Additional conditions ─────────────────────────────────────────

function buildFreedomFighterRelation(condition) {
    if (!condition || typeof condition !== 'object' || Array.isArray(condition)) return '';
    const configuredText = typeof condition.display_text === 'string' ? condition.display_text.trim() : '';
    const text = configuredText || 'Applicant must be the Son, Daughter, Wife or Widow of a Freedom Fighter.';
    return `<div class="freedom-fighter-relation-block" style="margin:10px 0; padding:10px 12px; background:rgba(124,58,237,.07); border:1.5px solid rgba(124,58,237,.28); border-left:4px solid #7c3aed; border-radius:8px;">
        <div style="font-size:11.5px; font-weight:700; color:#5b21b6; text-transform:uppercase; letter-spacing:.05em; margin-bottom:5px;">Freedom Fighter Eligibility</div>
        <div style="font-size:12.5px; color:#4c1d95; font-weight:500; line-height:1.5;">${escHtml(text)}</div>
    </div>`;
}

function buildAdditionalConditions(conditions) {
    if (!conditions || conditions.length === 0) return '';
    const rows = conditions.map(c => `
        <div style="display:flex; align-items:flex-start; gap:8px; margin-bottom:5px;">
            <span style="flex-shrink:0; width:16px; height:16px; border:2px solid #92400e; border-radius:3px; display:inline-block; margin-top:2px;"></span>
            <span style="font-size:12.5px; color:#6b3a10; font-weight:500; line-height:1.5;">${escHtml(c)}</span>
        </div>`).join('');
    return `<div class="conditions-block" style="margin:10px 0; padding:10px 12px; background:linear-gradient(135deg,#fffbf0,#fff8e8); border:1.5px solid #e8a825; border-left:4px solid #d97706; border-radius:8px;">
        <div style="font-size:11.5px; font-weight:700; color:#92400e; text-transform:uppercase; letter-spacing:.06em; margin-bottom:7px;">⚠ Verify before applying</div>
        ${rows}
    </div>`;
}

// ── SECTION F — Dependent scheme notice ───────────────────────────────────────

function buildDependentNotice(dependent_on, schemeMap) {
    if (!dependent_on || dependent_on.length === 0) return '';
    const notices = dependent_on.map(id => {
        const dep = schemeMap[id];
        const label = dep ? `"${dep.name}" (Scheme #${id})` : `Scheme #${id}`;
        return `<div style="font-size:12.5px; margin-bottom:3px;">ℹ️ This scheme requires you to also apply for ${escHtml(label)}</div>`;
    }).join('');
    return `<div class="dependent-block" style="margin:8px 0; padding:8px 12px; background:rgba(99,102,241,.1); border:1px solid rgba(99,102,241,.25); border-radius:7px;">${notices}</div>`;
}

// ── SECTION G — Documents ─────────────────────────────────────────────────────

function buildDocuments(docs) {
    if (!docs || docs.length === 0) return '';
    const items = docs.map(d => `<li style="font-size:12.5px; margin-bottom:3px; color:#3d2b1a;">📄 ${escHtml(d)}</li>`).join('');
    return `<div class="docs-block" style="margin:10px 0;">
        <div style="font-size:11.5px; font-weight:800; text-transform:uppercase; letter-spacing:.06em; color:#8a7560; margin-bottom:6px;">Documents required</div>
        <ul style="margin:0; padding-left:4px; list-style:none;">${items}</ul>
    </div>`;
}

// ── SECTION H — Official scholarship link action ─────────────────────────────

const OFFICIAL_MAHADBT_HOST = 'mahadbt.maharashtra.gov.in';
const BLOCKED_DIRECT_LINK_SCHEME_IDS = new Set();
const OFFICIAL_LINK_UNAVAILABLE_MSG = 'Official scheme link unavailable — check the MahaDBT portal manually.';
const GENERIC_PORTAL_NOTE = 'Generic portal link — search for this scheme after signing in.';

function classifyOfficialLink(link, schemeId) {
    const unavailable = {
        kind: 'unavailable',
        url: null,
        label: null,
        note: OFFICIAL_LINK_UNAVAILABLE_MSG,
    };

    if (schemeId !== null && schemeId !== undefined && schemeId !== '') {
        const numericId = Number(schemeId);
        if (Number.isInteger(numericId) && BLOCKED_DIRECT_LINK_SCHEME_IDS.has(numericId)) {
            return unavailable;
        }
    }

    if (typeof link !== 'string') return unavailable;
    const trimmed = link.trim();
    if (!trimmed) return unavailable;

    let parsed;
    try {
        parsed = new URL(trimmed);
    } catch (_) {
        return unavailable;
    }

    if (parsed.protocol !== 'https:') return unavailable;
    if (parsed.hostname.toLowerCase() !== OFFICIAL_MAHADBT_HOST) return unavailable;
    if (parsed.port || parsed.username || parsed.password) return unavailable;
    if (parsed.hash || trimmed.includes('#')) return unavailable;

    if (parsed.pathname === '/SchemeData/SchemeData') {
        const paramKeys = [...parsed.searchParams.keys()];
        if (paramKeys.length !== 1 || paramKeys[0] !== 'str') return unavailable;
        const strParam = parsed.searchParams.get('str');
        if (!strParam || !/^[A-Fa-f0-9]{64}$/.test(strParam)) return unavailable;
        if (parsed.search !== `?str=${strParam}`) return unavailable;
        return {
            kind: 'direct',
            url: parsed.href,
            label: 'View Official Scheme Page',
            note: '',
        };
    }

    if (parsed.pathname === '/login/login') {
        if (parsed.search || trimmed.includes('?')) return unavailable;
        return {
            kind: 'login',
            url: parsed.href,
            label: 'Open MahaDBT Portal',
            note: GENERIC_PORTAL_NOTE,
        };
    }

    return unavailable;
}

function buildApplyButton(link, schemeId) {
    const info = classifyOfficialLink(link, schemeId);
    if (info.kind === 'unavailable') {
        return `<span class="official-link-note official-link-unavailable">${escHtml(info.note)}</span>`;
    }

    const arrowSvg = `<svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" aria-hidden="true"><line x1="7" y1="17" x2="17" y2="7"/><polyline points="7 7 17 7 17 17"/></svg>`;
    const kindClass = info.kind === 'direct' ? 'official-link-direct' : 'official-link-login';
    const noteHtml = info.note
        ? `<span class="official-link-note">${escHtml(info.note)}</span>`
        : '';

    return `<a href="${escHtml(info.url)}" target="_blank" rel="noopener noreferrer" class="result-btn-primary official-link-btn ${kindClass}">${escHtml(info.label)} ${arrowSvg}</a>${noteHtml}`;
}

// ── Full card builder ─────────────────────────────────────────────────────────

function buildSchemeCard(scheme, schemeMap) {

    const {
        scheme_id, name, department, category_label, selection_type,
        match_status, match_status_label, unverified_conditions,
        failed_verified_rules, missing_student_info, matched_income_slab,
        benefits, seat_quota, additional_conditions, freedom_fighter_relation,
        dependent_on, documents_required, official_link,
    } = scheme;

    let cardClass = 'status-needs-verification';
    let accentColor = '#d97706';
    if (match_status === 'needs_student_information') {
        cardClass = 'status-needs-student-info';
        accentColor = '#3b82f6';
    } else if (match_status === 'fails_verified_rule') {
        cardClass = 'status-fails-verified';
        accentColor = '#dc2626';
    } else if (match_status === 'passes_verified_rules') {
        cardClass = 'status-passes-verified';
        accentColor = '#22c55e';
    } else if (match_status === 'needs_official_verification') {
        cardClass = 'status-needs-verification';
        accentColor = '#d97706';
    }

    return `
    <article class="result-card ${cardClass}" id="result-card-${scheme_id}" style="margin-bottom:20px; padding:24px 28px; background:#ffffff; border-radius:14px; border:1.5px solid #e8e0d5; border-left:4px solid ${accentColor}; box-shadow:0 2px 12px rgba(180,140,100,.10),0 1px 3px rgba(0,0,0,.06);">

        <!-- SECTION A: Badge -->
        <div class="result-card-top" style="margin-bottom:6px;">
            <div>${buildBadge(selection_type, match_status, match_status_label)}</div>
            ${category_label ? `<span class="result-benefit-pill">${escHtml(category_label)}</span>` : ''}
        </div>

        <!-- SECTION B: Identity -->
        <div class="result-scheme-name" style="font-size:17px; font-weight:700; color:#1a1208; letter-spacing:-0.01em;">${escHtml(name)}</div>
        <div class="result-dept" style="margin-bottom:4px; font-size:12.5px; color:#8a7560; font-weight:500;">
            🏛️ ${escHtml(department)}
        </div>

        <!-- SECTION B2: Verified rejection reasons -->
        ${buildFailedVerifiedRules(failed_verified_rules)}

        <!-- SECTION B3: Missing student information -->
        ${buildMissingStudentInfo(missing_student_info)}

        <!-- SECTION B4: Matched income slab -->
        ${buildMatchedIncomeSlab(matched_income_slab)}

        <!-- SECTION B5: Verified Freedom Fighter relationship requirement -->
        ${buildFreedomFighterRelation(freedom_fighter_relation)}

        <!-- SECTION C: Benefits -->
        ${buildBenefitsSummary(benefits)}

        <!-- SECTION D: Seat quota -->
        ${buildSeatQuota(seat_quota)}

        <!-- SECTION E: Unverified conditions -->
        ${buildUnverifiedConditions(unverified_conditions)}

        <!-- SECTION F: Additional conditions -->
        ${buildAdditionalConditions(additional_conditions)}

        <!-- SECTION F: Dependent notice -->
        ${buildDependentNotice(dependent_on, schemeMap)}

        <!-- SECTION G: Documents -->
        ${buildDocuments(documents_required)}

        <!-- SECTION H: Official link action -->
        <div class="result-actions" style="margin-top:12px;">
            ${buildApplyButton(official_link, scheme_id)}
        </div>

    </article>`;
}

// ── TASK 3 — Incompatibility banners ─────────────────────────────────────────

function buildIncompatibilityBanners(schemes) {
    const banners = [];

    // Rule A: schemes with incompatible_with: ["ALL"]
    const allExclusive = schemes.filter(s =>
        Array.isArray(s.incompatible_with) && s.incompatible_with.includes('ALL')
    );
    if (allExclusive.length > 0 && schemes.length > 1) {
        const nameList = allExclusive.map(s => `<strong>${escHtml(s.name)}</strong>`).join(', ');
        banners.push(`
        <div class="incompat-banner" role="alert" style="margin-bottom:16px; padding:12px 16px;
            background:#fffbeb; border:1.5px solid #f59e0b; border-left:5px solid #b45309; border-radius:9px;
            font-size:13px; color:#7c2d12; line-height:1.6;">
            ⚠️ Some schemes below are mutually exclusive — you can only apply to <strong>ONE</strong> of: ${nameList}
        </div>`);
    }

    // Rule B: pairwise mutual incompatibility
    const warned = new Set();
    for (let i = 0; i < schemes.length; i++) {
        for (let j = i + 1; j < schemes.length; j++) {
            const a = schemes[i], b = schemes[j];
            const pairKey = `${Math.min(a.scheme_id, b.scheme_id)}-${Math.max(a.scheme_id, b.scheme_id)}`;
            if (warned.has(pairKey)) continue;
            const aIncompat = Array.isArray(a.incompatible_with) && a.incompatible_with.includes(b.scheme_id);
            const bIncompat = Array.isArray(b.incompatible_with) && b.incompatible_with.includes(a.scheme_id);
            if (aIncompat || bIncompat) {
                warned.add(pairKey);
                banners.push(`
                <div class="incompat-banner" role="alert" style="margin-bottom:16px; padding:12px 16px;
                    background:#fffbeb; border:1.5px solid #f59e0b; border-left:5px solid #b45309; border-radius:9px;
                    font-size:13px; color:#7c2d12; line-height:1.6;">
                    ⚠️ <strong>${escHtml(a.name)}</strong> and <strong>${escHtml(b.name)}</strong> are mutually exclusive — you can only apply to one of these two.
                </div>`);
            }
        }
    }

    return banners.join('');
}

// ── Reset & wiring ────────────────────────────────────────────────────────────

function resetEligibility() {

    const disWrap = document.getElementById('elig-disability-percent-wrap');
    if (disWrap) disWrap.style.display = 'none';

    const resultsEl = document.getElementById('elig-results');
    if (resultsEl) resultsEl.classList.remove('visible');

    clearIncompatibilityBanners();

    const countEl = document.getElementById('elig-results-count');
    if (countEl) countEl.textContent = 'Eligibility Results';

    const stack = document.getElementById('elig-cards-stack');
    if (stack) stack.innerHTML = '';

    document.getElementById('elig-form-card').style.display = '';
    const panel = document.getElementById('panel-eligibility');
    if (panel) window.scrollTo({ top: panel.offsetTop - 120, behavior: 'smooth' });
}

// ── Toast helper (re-use existing if present) ─────────────────────────────────

function showEligToast(msg) {
    if (typeof showToast === 'function') { showToast(msg); return; }
    // Minimal fallback toast
    const t = document.createElement('div');
    t.textContent = msg;
    Object.assign(t.style, {
        position: 'fixed', bottom: '24px', left: '50%', transform: 'translateX(-50%)',
        background: '#1e1e1e', color: '#fff', padding: '10px 20px', borderRadius: '8px',
        fontSize: '13px', zIndex: 9999, boxShadow: '0 4px 20px rgba(0,0,0,.4)',
        pointerEvents: 'none', opacity: '0', transition: 'opacity .25s',
    });
    document.body.appendChild(t);
    requestAnimationFrame(() => { t.style.opacity = '1'; });
    setTimeout(() => { t.style.opacity = '0'; setTimeout(() => t.remove(), 300); }, 3200);
}

// ── DOMContentLoaded wiring ───────────────────────────────────────────────────

document.addEventListener('DOMContentLoaded', function () {
    const eligForm = document.getElementById('elig-form');
    if (eligForm) eligForm.addEventListener('submit', runEligibilityCheck);

    const resetBtn = document.querySelector('.elig-reset-btn');
    if (resetBtn) resetBtn.addEventListener('click', resetEligibility);

    const disSel = document.getElementById('elig-disability');
    if (disSel) disSel.addEventListener('change', function () {
        const wrap = document.getElementById('elig-disability-percent-wrap');
        if (wrap) wrap.style.display = (this.value === 'yes') ? '' : 'none';
    });

    const courseSel = document.getElementById('elig-course');
    if (courseSel) courseSel.addEventListener('change', updateAcademicFieldVisibility);

    const streamSel = document.getElementById('elig-stream');
    if (streamSel) streamSel.addEventListener('change', updateAcademicFieldVisibility);

    updateAcademicFieldVisibility();
});
