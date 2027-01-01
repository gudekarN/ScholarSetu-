import json
import os
import re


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
    "specific_courses",
    "allowed_courses",
    "class_levels",
    "eligible_classes",
    "eligible_streams",
    "course_streams",
    "eligible_directorates",
    "applicant_types",
    "admission_types",
    "freedom_fighter_relation",
    "income_criteria",
    "income_slabs",
    "disability_required",
    "minimum_disability_percentage",
    "employment_required",
    "previous_exam",
    "min_previous_percentage",
    "min_percentage_by_stream",
    "subject_min_percentages",
    "max_gap_years",
    "max_gap_years_op",
}

_PREVIOUS_EXAM_PERCENT_FIELD = {
    "ssc": "ssc_percentage",
    "hsc": "hsc_percentage",
    "graduation": "graduation_percentage",
}

_SUBJECT_PERCENT_FIELD = {
    "mathematics": "hsc_math_percentage",
    "math": "hsc_math_percentage",
    "maths": "hsc_math_percentage",
    "physics": "hsc_physics_percentage",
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


def _is_valid_percentage(value):
    if isinstance(value, bool):
        return False
    if isinstance(value, (int, float)):
        import math
        return math.isfinite(value) and 0 <= value <= 100
    return False


def _is_valid_gap_years(value):
    if isinstance(value, bool):
        return False
    if isinstance(value, int):
        return value >= 0
    if isinstance(value, float):
        import math
        return math.isfinite(value) and value.is_integer() and value >= 0
    return False


def _compare_numeric(actual, bound, op, default_op):
    operator_key = str(op or default_op).strip().lower()
    comparator = _COMPARISON_OPS.get(operator_key)
    if comparator is None:
        raise ValueError(f"Unsupported comparison operator: {op!r}")
    return comparator(actual, bound)


def _normalize_token(value):
    if _is_missing(value):
        return ""
    text = str(value).strip().casefold().replace(".", "")
    text = " ".join(text.split())
    return re.sub(r"\s*&\s*", "&", text)


def _add_unique(items, value):
    if value not in items:
        items.append(value)


def _extract_user_course_types(inputs):
    raw_types = inputs.get("course_types")
    if isinstance(raw_types, (list, tuple, set)):
        cleaned = tuple(
            str(item).strip() for item in raw_types if not _is_missing(item)
        )
        if cleaned:
            return cleaned
    scalar_type = inputs.get("course_type")
    if not _is_missing(scalar_type):
        return (str(scalar_type).strip(),)
    return ()


def _extract_user_canonical_courses(inputs):
    raw_courses = inputs.get("canonical_courses")
    if isinstance(raw_courses, (list, tuple, set)):
        return tuple(
            token for item in raw_courses if (token := _normalize_token(item))
        )
    return ()


_ENTRANCE_ADMISSION_TYPES = {"CET", "NEET", "Merit"}


def _parse_bool_flag(value):
    if isinstance(value, bool):
        return value
    return None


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

    # 6a — Exact course lists (no substring matching; generic selections require course_code)
    has_active_exact_course_rule = False
    user_canonical_courses = _extract_user_canonical_courses(inputs)
    for course_list_key in ("specific_courses", "allowed_courses"):
        allowed_list = elig.get(course_list_key)
        if allowed_list and course_list_key not in unverified_keys:
            has_active_exact_course_rule = True
            allowed_tokens = {
                _normalize_token(item) for item in allowed_list if _normalize_token(item)
            }
            if not user_canonical_courses:
                _add_unique(missing_student_info, "course_code")
            elif allowed_tokens.isdisjoint(user_canonical_courses):
                _add_unique(failed_verified_rules, course_list_key)

    exact_course_ambiguous = has_active_exact_course_rule and not user_canonical_courses

    # 6b — Course Type (multi-type aware; "Any" wildcard applies ONLY to course_types)
    ctypes = elig.get("course_types")
    if ctypes and "course_types" not in unverified_keys:
        normalized_allowed_types = {_normalize_token(ct) for ct in ctypes if _normalize_token(ct)}
        if "any" not in normalized_allowed_types:
            user_ctypes = _extract_user_course_types(inputs)
            if not user_ctypes:
                _add_unique(missing_student_info, "course_type")
            else:
                normalized_user_types = {_normalize_token(ct) for ct in user_ctypes}
                stream_dependent_science_ambiguous = (
                    inputs.get("course_code") == "UG-Other-NonProf"
                    and _is_missing(inputs.get("stream"))
                    and normalized_allowed_types == {"science"}
                )
                if (
                    normalized_user_types.isdisjoint(normalized_allowed_types)
                    and not exact_course_ambiguous
                    and not stream_dependent_science_ambiguous
                ):
                    _add_unique(failed_verified_rules, "course_types")

    # 6c — School class restrictions
    for class_key in ("class_levels", "eligible_classes"):
        req_classes = elig.get(class_key)
        if req_classes and class_key not in unverified_keys:
            user_class = inputs.get("current_class")
            if _is_missing(user_class):
                _add_unique(missing_student_info, "current_class")
            else:
                allowed_classes = {
                    _normalize_token(item) for item in req_classes if _normalize_token(item)
                }
                if _normalize_token(user_class) not in allowed_classes:
                    _add_unique(failed_verified_rules, class_key)

    # 6d — Stream restrictions
    for stream_key in ("eligible_streams", "course_streams"):
        req_streams = elig.get(stream_key)
        if req_streams and stream_key not in unverified_keys:
            user_stream = inputs.get("stream")
            if _is_missing(user_stream):
                _add_unique(missing_student_info, "stream")
            else:
                allowed_streams = {
                    _normalize_token(item) for item in req_streams if _normalize_token(item)
                }
                if _normalize_token(user_stream) not in allowed_streams:
                    _add_unique(failed_verified_rules, stream_key)

    # 6e — Eligible directorates (fail-safe; needs_institution_info checked BEFORE disjointness)
    scheme_dirs = elig.get("eligible_directorates")
    if scheme_dirs and "eligible_directorates" not in unverified_keys:
        allowed_dirs = {_normalize_token(d) for d in scheme_dirs if _normalize_token(d)}
        ev_status = inputs.get("directorate_evidence_status")
        course_dirs = tuple(inputs.get("course_directorates") or ())
        norm_course_dirs = {_normalize_token(d) for d in course_dirs if _normalize_token(d)}
        needs_inst = bool(inputs.get("directorate_needs_institution_info"))
        has_validated_inst_authority = bool(inputs.get("institution_authority_verified"))

        if ev_status == "confirmed":
            # Never fail or pass institution-dependent courses from static metadata alone.
            if needs_inst and not has_validated_inst_authority:
                _add_unique(unverified_conditions, "eligible_directorates")
                scheme_needs_verification = True
            elif not norm_course_dirs:
                _add_unique(unverified_conditions, "eligible_directorates")
                scheme_needs_verification = True
            elif norm_course_dirs.isdisjoint(allowed_dirs):
                _add_unique(failed_verified_rules, "eligible_directorates")
        elif ev_status == "generic_ambiguous":
            _add_unique(missing_student_info, "course_code")
        elif ev_status in {"multi_ambiguous", "partial_portal_only", "unverified"}:
            _add_unique(unverified_conditions, "eligible_directorates")
            scheme_needs_verification = True
        else:
            # Missing or unknown directorate metadata fails safely to verification.
            _add_unique(unverified_conditions, "eligible_directorates")
            scheme_needs_verification = True

    # 7 — Applicant Type ("Student" acts as wildcard — matches any applicant type)
    # Dependent status (is_dependent) is evaluated separately from Day Scholar / Hosteller residency.
    atypes = elig.get("applicant_types")
    if atypes and "Student" not in atypes and "applicant_types" not in unverified_keys:
        non_dependent_types = [t for t in atypes if t != "Dependent"]
        has_dependent = "Dependent" in atypes
        if has_dependent and not non_dependent_types:
            user_dep = _parse_bool_flag(inputs.get("is_dependent"))
            if user_dep is None:
                _add_unique(missing_student_info, "is_dependent")
            elif not user_dep:
                _add_unique(failed_verified_rules, "applicant_types")
        else:
            user_atype = inputs.get("applicant_type")
            user_dep = _parse_bool_flag(inputs.get("is_dependent")) if has_dependent else None
            residency_match = (not _is_missing(user_atype)) and (user_atype in non_dependent_types)
            dependent_match = has_dependent and (user_dep is True)
            if residency_match or dependent_match:
                pass
            elif _is_missing(user_atype) or (has_dependent and user_dep is None):
                if _is_missing(user_atype):
                    _add_unique(missing_student_info, "applicant_type")
                if has_dependent and user_dep is None:
                    _add_unique(missing_student_info, "is_dependent")
            else:
                _add_unique(failed_verified_rules, "applicant_types")

    # 7b — Freedom Fighter relationship (structured verified condition, Scheme 37 only)
    ff_rule = elig.get("freedom_fighter_relation")
    if ff_rule and "freedom_fighter_relation" not in unverified_keys:
        if not isinstance(ff_rule, dict):
            _add_unique(unverified_conditions, "freedom_fighter_relation")
            scheme_needs_verification = True
        else:
            accepted_relations = {
                _normalize_token(item)
                for item in (ff_rule.get("accepted") or ())
                if _normalize_token(item)
            }
            not_applicable_relations = {
                _normalize_token(item)
                for item in (ff_rule.get("not_applicable") or ())
                if _normalize_token(item)
            }
            user_ff_relation = inputs.get("freedom_fighter_relation")
            if _is_missing(user_ff_relation):
                _add_unique(missing_student_info, "freedom_fighter_relation")
            else:
                normalized_ff_relation = _normalize_token(user_ff_relation)
                if normalized_ff_relation in accepted_relations:
                    pass
                elif normalized_ff_relation in not_applicable_relations:
                    _add_unique(failed_verified_rules, "freedom_fighter_relation")
                else:
                    _add_unique(missing_student_info, "freedom_fighter_relation")

    # 8 — Admission Type (CAP treated as subset of Regular;
    # entrance/merit bases CET/NEET/Merit are evaluated independently from Regular/CAP.)
    adm = elig.get("admission_types")
    if adm and "admission_types" not in unverified_keys:
        entrance_req = [a for a in adm if a in _ENTRANCE_ADMISSION_TYPES]
        process_req = [a for a in adm if a not in _ENTRANCE_ADMISSION_TYPES]

        if process_req:
            user_adm = inputs.get("admission_type")
            if _is_missing(user_adm):
                _add_unique(missing_student_info, "admission_type")
            elif not (user_adm in process_req or ("Regular" in process_req and user_adm == "CAP")):
                _add_unique(failed_verified_rules, "admission_types")

        if entrance_req:
            user_exam = inputs.get("admission_exam_type")
            if _is_missing(user_exam):
                _add_unique(missing_student_info, "admission_exam_type")
            elif _normalize_token(user_exam) not in {_normalize_token(a) for a in entrance_req}:
                _add_unique(failed_verified_rules, "admission_types")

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
        if not isinstance(user_disability, bool):
            _add_unique(missing_student_info, "disability")
        elif not user_disability:
            _add_unique(failed_verified_rules, "disability_required")
        elif "minimum_disability_percentage" not in unverified_keys:
            min_dis = elig.get("minimum_disability_percentage")
            user_dis = inputs.get("disability_percentage")
            if _is_missing(user_dis) or not _is_valid_percentage(user_dis):
                _add_unique(missing_student_info, "disability_percentage")
            elif min_dis is not None and user_dis < min_dis:
                _add_unique(failed_verified_rules, "minimum_disability_percentage")
            elif min_dis is None and user_dis < 40:
                _add_unique(failed_verified_rules, "minimum_disability_percentage")

    # 11 — Employment
    if elig.get("employment_required") is not None and "employment_required" not in unverified_keys:
        user_emp = inputs.get("employment_status")
        if _is_missing(user_emp):
            missing_student_info.append("employment_status")
        elif user_emp != "Unemployed":
            failed_verified_rules.append("employment_required")

    # 12 — Percentage (exam-specific when previous_exam is declared; legacy fallback otherwise)
    min_pct = elig.get("min_previous_percentage")
    if min_pct is not None and min_pct > 0 and "min_previous_percentage" not in unverified_keys:
        prev_exam = elig.get("previous_exam")
        if not _is_missing(prev_exam) and "previous_exam" not in unverified_keys:
            exam_field = _PREVIOUS_EXAM_PERCENT_FIELD.get(_normalize_token(prev_exam))
            if exam_field is None:
                _add_unique(unverified_conditions, "previous_exam")
                scheme_needs_verification = True
            else:
                user_pct = inputs.get(exam_field)
                if _is_missing(user_pct) or not _is_valid_percentage(user_pct):
                    _add_unique(missing_student_info, exam_field)
                elif not _compare_numeric(
                    user_pct, min_pct, elig.get("min_previous_percentage_op"), "gte"
                ):
                    _add_unique(failed_verified_rules, "min_previous_percentage")
        elif _is_missing(prev_exam):
            user_pct = inputs.get("percentage")
            if _is_missing(user_pct) or not _is_valid_percentage(user_pct):
                _add_unique(missing_student_info, "percentage")
            elif user_pct < min_pct:
                _add_unique(failed_verified_rules, "min_previous_percentage")

    # 12b — Stream-specific percentage thresholds (e.g., Scheme 31 Eklavya)
    stream_thresholds = elig.get("min_percentage_by_stream")
    if (
        isinstance(stream_thresholds, dict)
        and stream_thresholds
        and "min_percentage_by_stream" not in unverified_keys
    ):
        grad_stream = inputs.get("graduation_stream")
        grad_pct = inputs.get("graduation_percentage")
        if _is_missing(grad_stream):
            _add_unique(missing_student_info, "graduation_stream")
        if _is_missing(grad_pct) or not _is_valid_percentage(grad_pct):
            _add_unique(missing_student_info, "graduation_percentage")
        if not _is_missing(grad_stream) and not _is_missing(grad_pct) and _is_valid_percentage(grad_pct):
            normalized_thresholds = {
                _normalize_token(k): v for k, v in stream_thresholds.items()
            }
            threshold = normalized_thresholds.get(_normalize_token(grad_stream))
            if threshold is None or grad_pct < threshold:
                _add_unique(failed_verified_rules, "min_percentage_by_stream")

    # 12c — Subject-specific minimum percentages (e.g., Scheme 33 Mathematics/Physics > 60%)
    subject_rules = elig.get("subject_min_percentages")
    if subject_rules and "subject_min_percentages" not in unverified_keys:
        for rule in subject_rules:
            if not isinstance(rule, dict):
                _add_unique(unverified_conditions, "subject_min_percentages")
                scheme_needs_verification = True
                continue
            subject_key = _normalize_token(rule.get("subject"))
            field_name = _SUBJECT_PERCENT_FIELD.get(subject_key)
            if field_name is None:
                _add_unique(unverified_conditions, "subject_min_percentages")
                scheme_needs_verification = True
                continue
            actual = inputs.get(field_name)
            if _is_missing(actual) or not _is_valid_percentage(actual):
                _add_unique(missing_student_info, field_name)
                continue
            bound = rule.get("min")
            if bound is not None and not _compare_numeric(
                actual, bound, rule.get("op"), "gte"
            ):
                _add_unique(failed_verified_rules, "subject_min_percentages")

    # 13 — Gap Years (default inclusive "lte" preserves existing schemes; explicit max_gap_years_op e.g. "lt")
    max_gap = elig.get("max_gap_years")
    if max_gap is not None and "max_gap_years" not in unverified_keys:
        user_gap = inputs.get("gap_years")
        if _is_missing(user_gap) or not _is_valid_gap_years(user_gap):
            _add_unique(missing_student_info, "gap_years")
        elif not _compare_numeric(
            user_gap, max_gap, elig.get("max_gap_years_op"), "lte"
        ):
            _add_unique(failed_verified_rules, "max_gap_years")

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
        "freedom_fighter_relation": elig.get("freedom_fighter_relation"),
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