import json
import os


def get_academic_year():
    from datetime import datetime
    today = datetime.today()
    if today.month >= 6:
        return f"{today.year}-{str(today.year + 1)[-2:]}"
    else:
        return f"{today.year - 1}-{str(today.year)[-2:]}"


MATCH_STATUS_FAILS_VERIFIED = "fails_verified_rule"
MATCH_STATUS_PASSES_VERIFIED = "passes_verified_rules"
MATCH_STATUS_NEEDS_STUDENT_INFO = "needs_student_information"
MATCH_STATUS_NEEDS_OFFICIAL_VERIFICATION = "needs_official_verification"

MATCH_STATUS_LABELS = {
    MATCH_STATUS_FAILS_VERIFIED: "Fails a verified rule",
    MATCH_STATUS_PASSES_VERIFIED: "Passes verified rules",
    MATCH_STATUS_NEEDS_STUDENT_INFO: "Needs student information",
    MATCH_STATUS_NEEDS_OFFICIAL_VERIFICATION: "Needs official verification",
}

_ACTIVE_RULE_KEYS = {
    "domicile",
    "caste_categories",
    "religion",
    "gender",
    "course_levels",
    "course_types",
    "applicant_types",
    "admission_types",
    "income_criteria",
    "income_slabs",
    "disability_required",
    "minimum_disability_percentage",
    "employment_required",
    "min_previous_percentage",
    "max_gap_years",
}

_UNVERIFIED_STATUS_VALUES = {"unverified", "needs_official_verification"}


# Application-level whole-rupee input validation limit (NOT an official MahaDBT eligibility threshold).
MAX_ANNUAL_INCOME = 100_000_000

_COMPARISON_OPS = {
    "gt": lambda actual, bound: actual > bound,
    "gte": lambda actual, bound: actual >= bound,
    "lt": lambda actual, bound: actual < bound,
    "lte": lambda actual, bound: actual <= bound,
}


def _is_valid_income(value):
    if isinstance(value, bool):
        return False
    if isinstance(value, int):
        return 0 <= value <= MAX_ANNUAL_INCOME
    if isinstance(value, float):
        import math
        return math.isfinite(value) and value.is_integer() and 0 <= value <= MAX_ANNUAL_INCOME
    return False


def _compare_income(actual, bound, op, default_op):
    operator_key = str(op or default_op).strip().lower()
    comparator = _COMPARISON_OPS.get(operator_key)
    if comparator is None:
        raise ValueError(f"Unsupported income comparison operator: {op!r}")
    return comparator(actual, bound)


def _normalize_ssc_status(value):
    if _is_missing(value):
        return None
    text = str(value).strip().casefold()
    if text in {"pass", "ssc pass"}:
        return "Pass"
    if text in {"fail", "ssc fail"}:
        return "Fail"
    return None


def _slab_required_ssc_status(slab):
    raw = slab.get("ssc_status")
    if raw is not None:
        return _normalize_ssc_status(raw)
    cond = str(slab.get("condition") or "").strip().casefold()
    if cond == "ssc pass":
        return "Pass"
    if cond == "ssc fail":
        return "Fail"
    return None


def _slab_matches_income(slab, income_value):
    if slab.get("min") is not None:
        if not _compare_income(income_value, slab["min"], slab.get("min_op"), "gte"):
            return False
    if slab.get("max") is not None:
        if not _compare_income(income_value, slab["max"], slab.get("max_op"), "lte"):
            return False
    return True


def _is_missing(value):
    if value is None:
        return True
    if isinstance(value, str) and not value.strip():
        return True
    return False


def _collect_unverified_conditions(scholarship, elig):
    unverified_list = []
    unverified_keys = set()

    def add_unverified(item, is_key=False):
        if not item:
            return
        text = str(item).strip()
        if not text:
            return
        if text not in unverified_list:
            unverified_list.append(text)
        if is_key:
            unverified_keys.add(text)

    for entry in (scholarship.get("unverified_conditions") or ()):
        add_unverified(entry, is_key=True)

    rule_evidence = scholarship.get("rule_evidence")
    if isinstance(rule_evidence, dict):
        for rule_key, status in rule_evidence.items():
            if str(status or "").strip().lower() in _UNVERIFIED_STATUS_VALUES:
                add_unverified(rule_key, is_key=True)

    for key, value in elig.items():
        if key not in _ACTIVE_RULE_KEYS and value not in (None, [], {}):
            add_unverified(key, is_key=True)

    verification_status = str(scholarship.get("verification_status") or "").strip().lower()
    needs_verification = bool(unverified_list) or verification_status in _UNVERIFIED_STATUS_VALUES
    return unverified_list, unverified_keys, needs_verification


def _evaluate_scheme(inputs, scholarship):
    elig = scholarship.get("eligibility", {})
    unverified_conditions, unverified_keys, scheme_needs_verification = (
        _collect_unverified_conditions(scholarship, elig)
    )
    failed_verified_rules = []
    missing_student_info = []

    # 1 — Domicile
    dom = elig.get("domicile")
    if dom and "domicile" not in unverified_keys:
        user_dom = inputs.get("domicile")
        if _is_missing(user_dom):
            missing_student_info.append("domicile")
        elif user_dom != dom:
            failed_verified_rules.append("domicile")

    # 2 — Caste
    castes = elig.get("caste_categories")
    if castes and "caste_categories" not in unverified_keys:
        user_caste = inputs.get("caste")
        if _is_missing(user_caste):
            missing_student_info.append("caste")
        elif user_caste not in castes:
            failed_verified_rules.append("caste_categories")

    # 3 — Religion
    rel = elig.get("religion")
    if rel and "religion" not in unverified_keys:
        user_rel = inputs.get("religion")
        if _is_missing(user_rel):
            missing_student_info.append("religion")
        elif user_rel not in rel:
            failed_verified_rules.append("religion")

    # 4 — Gender
    gen = elig.get("gender")
    if gen and "gender" not in unverified_keys:
        user_gen = inputs.get("gender")
        if _is_missing(user_gen):
            missing_student_info.append("gender")
        elif user_gen not in gen:
            failed_verified_rules.append("gender")

    # 5 — Course Level
    levels = elig.get("course_levels")
    if levels and "course_levels" not in unverified_keys:
        user_level = inputs.get("course_level")
        if _is_missing(user_level):
            missing_student_info.append("course_level")
        elif user_level not in levels:
            failed_verified_rules.append("course_levels")

    # 6 — Course Type
    ctypes = elig.get("course_types")
    if ctypes and "course_types" not in unverified_keys:
        user_ctype = inputs.get("course_type")
        if _is_missing(user_ctype):
            missing_student_info.append("course_type")
        elif user_ctype not in ctypes:
            failed_verified_rules.append("course_types")

    # 7 — Applicant Type ("Student" acts as wildcard — matches any applicant type)
    atypes = elig.get("applicant_types")
    if atypes and "Student" not in atypes and "applicant_types" not in unverified_keys:
        user_atype = inputs.get("applicant_type")
        if _is_missing(user_atype):
            missing_student_info.append("applicant_type")
        elif user_atype not in atypes:
            failed_verified_rules.append("applicant_types")

    # 8 — Admission Type (CAP treated as subset of Regular)
    adm = elig.get("admission_types")
    if adm and "admission_types" not in unverified_keys:
        user_adm = inputs.get("admission_type")
        if _is_missing(user_adm):
            missing_student_info.append("admission_type")
        elif not (user_adm in adm or ("Regular" in adm and user_adm == "CAP")):
            failed_verified_rules.append("admission_types")

    # 9 — Income (explicit comparison operators; no blanket ₹8L slab ceiling)
    matched_income_slab = None
    ic = elig.get("income_criteria")
    if ic and "income_criteria" not in unverified_keys:
        has_bound = ic.get("max") is not None or ic.get("min") is not None
        if has_bound:
            raw_income = inputs.get("income")
            if _is_missing(raw_income) or not _is_valid_income(raw_income):
                missing_student_info.append("income")
            else:
                income_failed = False
                if ic.get("max") is not None and not _compare_income(
                    raw_income, ic["max"], ic.get("max_op"), "lte"
                ):
                    income_failed = True
                if not income_failed and ic.get("min") is not None and not _compare_income(
                    raw_income, ic["min"], ic.get("min_op"), "gte"
                ):
                    income_failed = True
                if income_failed:
                    failed_verified_rules.append("income_criteria")

    slabs = elig.get("income_slabs")
    if slabs and "income_slabs" not in unverified_keys:
        raw_income = inputs.get("income")
        requires_ssc = any(_slab_required_ssc_status(slab) is not None for slab in slabs)
        user_ssc = _normalize_ssc_status(inputs.get("ssc_status"))

        if _is_missing(raw_income) or not _is_valid_income(raw_income):
            if "income" not in missing_student_info:
                missing_student_info.append("income")
        if requires_ssc and user_ssc is None:
            if "ssc_status" not in missing_student_info:
                missing_student_info.append("ssc_status")

        if (
            not _is_missing(raw_income)
            and _is_valid_income(raw_income)
            and (not requires_ssc or user_ssc is not None)
        ):
            applicable_slabs = [
                slab for slab in slabs
                if (
                    _slab_required_ssc_status(slab) is None
                    or _slab_required_ssc_status(slab) == user_ssc
                )
            ]
            matching_slabs = [
                slab for slab in applicable_slabs
                if _slab_matches_income(slab, raw_income)
            ]
            if len(matching_slabs) == 1:
                matched_income_slab = matching_slabs[0]
            elif len(matching_slabs) == 0:
                failed_verified_rules.append("income_slabs")
            else:
                # Overlapping slabs must never guess — require official verification.
                if "income_slabs" not in unverified_conditions:
                    unverified_conditions.append("income_slabs")
                scheme_needs_verification = True

    # 10 — Disability
    if elig.get("disability_required") and "disability_required" not in unverified_keys:
        user_disability = inputs.get("disability")
        if _is_missing(user_disability):
            missing_student_info.append("disability")
        elif not user_disability:
            failed_verified_rules.append("disability_required")
        elif "minimum_disability_percentage" not in unverified_keys:
            min_dis = elig.get("minimum_disability_percentage")
            user_dis = inputs.get("disability_percentage")
            if _is_missing(user_dis):
                missing_student_info.append("disability_percentage")
            elif min_dis is not None and user_dis < min_dis:
                failed_verified_rules.append("minimum_disability_percentage")
            elif min_dis is None and user_dis < 40:
                failed_verified_rules.append("minimum_disability_percentage")

    # 11 — Employment
    if elig.get("employment_required") is not None and "employment_required" not in unverified_keys:
        user_emp = inputs.get("employment_status")
        if _is_missing(user_emp):
            missing_student_info.append("employment_status")
        elif user_emp != "Unemployed":
            failed_verified_rules.append("employment_required")

    # 12 — Percentage
    min_pct = elig.get("min_previous_percentage")
    if min_pct is not None and min_pct > 0 and "min_previous_percentage" not in unverified_keys:
        user_pct = inputs.get("percentage")
        if _is_missing(user_pct):
            missing_student_info.append("percentage")
        elif user_pct < min_pct:
            failed_verified_rules.append("min_previous_percentage")

    # 13 — Gap Years
    max_gap = elig.get("max_gap_years")
    if max_gap is not None and "max_gap_years" not in unverified_keys:
        user_gap = inputs.get("gap_years")
        if _is_missing(user_gap):
            missing_student_info.append("gap_years")
        elif user_gap > max_gap:
            failed_verified_rules.append("max_gap_years")

    if failed_verified_rules:
        match_status = MATCH_STATUS_FAILS_VERIFIED
    elif missing_student_info:
        match_status = MATCH_STATUS_NEEDS_STUDENT_INFO
    elif scheme_needs_verification:
        match_status = MATCH_STATUS_NEEDS_OFFICIAL_VERIFICATION
    else:
        match_status = MATCH_STATUS_PASSES_VERIFIED

    return {
        "scheme_id":             scholarship.get("scheme_id"),
        "name":                  scholarship.get("name"),
        "department":            scholarship.get("department"),
        "category":              scholarship.get("category"),
        "category_label":        scholarship.get("category_label"),
        "selection_type":        scholarship.get("selection_type"),
        "benefits":              scholarship.get("benefits"),
        "seat_quota":            scholarship.get("seat_quota"),
        "additional_conditions": elig.get("additional_conditions"),
        "incompatible_with":     scholarship.get("incompatible_with"),
        "compatible_with":       scholarship.get("compatible_with"),
        "dependent_on":          scholarship.get("dependent_on"),
        "documents_required":    scholarship.get("documents_required"),
        "official_link":         scholarship.get("official_link"),
        "match_status":          match_status,
        "match_status_label":    MATCH_STATUS_LABELS[match_status],
        "failed_verified_rules": failed_verified_rules,
        "missing_student_info":  missing_student_info,
        "unverified_conditions": unverified_conditions,
        "matched_income_slab":   matched_income_slab,
    }


def evaluate_eligibility_statuses(inputs, scholarships):
    return [_evaluate_scheme(inputs, scholarship) for scholarship in scholarships]


def check_eligibility(inputs, scholarships):
    return [
        item for item in evaluate_eligibility_statuses(inputs, scholarships)
        if not item["failed_verified_rules"] and not item["missing_student_info"]
    ]