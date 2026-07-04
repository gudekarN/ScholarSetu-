import json
import os


def get_academic_year():
    from datetime import datetime
    today = datetime.today()
    if today.month >= 6:
        return f"{today.year}-{str(today.year + 1)[-2:]}"
    else:
        return f"{today.year - 1}-{str(today.year)[-2:]}"


def check_eligibility(inputs, scholarships):
    eligible = []

    for scholarship in scholarships:
        elig = scholarship.get("eligibility", {})

        # 1 — Domicile
        dom = elig.get("domicile")
        if dom and inputs.get("domicile") != dom:
            continue

        # 2 — Caste
        castes = elig.get("caste_categories")
        if castes and inputs.get("caste") not in castes:
            continue

        # 3 — Religion
        rel = elig.get("religion")
        if rel and inputs.get("religion") not in rel:
            continue

        # 4 — Gender
        gen = elig.get("gender")
        if gen and inputs.get("gender") not in gen:
            continue

        # 5 — Course Level
        levels = elig.get("course_levels")
        if levels and inputs.get("course_level") not in levels:
            continue

        # 6 — Course Type
        ctypes = elig.get("course_types")
        if ctypes and inputs.get("course_type") not in ctypes:
            continue

        # 7 — Applicant Type ("Student" acts as wildcard — matches any applicant type)
        atypes = elig.get("applicant_types")
        if atypes and "Student" not in atypes and inputs.get("applicant_type") not in atypes:
            continue

        # 8 — Admission Type (CAP treated as subset of Regular)
        adm = elig.get("admission_types")
        if adm:
            user_adm = inputs.get("admission_type")
            if not (user_adm in adm or ("Regular" in adm and user_adm == "CAP")):
                continue

        # 9 — Income
        ic = elig.get("income_criteria")
        if ic:
            user_income = inputs.get("income", 0)
            if ic.get("max") is not None and user_income > ic["max"]:
                continue
            if ic.get("min") is not None and user_income < ic["min"]:
                continue
        if elig.get("income_slabs") and inputs.get("income", 0) > 800000:
            continue

        # 10 — Disability
        if elig.get("disability_required"):
            if not inputs.get("disability"):
                continue
            min_dis = elig.get("minimum_disability_percentage")
            user_dis = inputs.get("disability_percentage", 0)
            if min_dis is not None and user_dis < min_dis:
                continue
            elif min_dis is None and user_dis < 40:
                continue

        # 11 — Employment
        if elig.get("employment_required") is not None:
            if inputs.get("employment_status") != "Unemployed":
                continue

        # 12 — Percentage
        min_pct = elig.get("min_previous_percentage")
        if min_pct is not None and min_pct > 0:
            user_pct = inputs.get("percentage")
            if user_pct is None or user_pct < min_pct:
                continue

        # 13 — Gap Years
        max_gap = elig.get("max_gap_years")
        if max_gap is not None:
            user_gap = inputs.get("gap_years")
            if user_gap is None or user_gap > max_gap:
                continue

        eligible.append({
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
        })

    return eligible