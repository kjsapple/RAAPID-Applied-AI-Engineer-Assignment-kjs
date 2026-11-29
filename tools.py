import time
from typing import Dict, Any

# Mock CMS-HCC v28 ICD-10 mapping table (illustrative mock data for take-home)
MOCK_ICD10_HCC_DB: Dict[str, Dict[str, Any]] = {
    "E11.22": {
        "icd10": "E11.22",
        "description": "Type 2 diabetes mellitus with diabetic chronic kidney disease",
        "hcc_v28": "HCC 37",
        "hcc_label": "Diabetes with Chronic Complications",
        "raf_weight_est": 0.166,
        "requires_additional_code": True,
    },
    "N18.32": {
        "icd10": "N18.32",
        "description": "Chronic kidney disease, stage 3b",
        "hcc_v28": "HCC 329",
        "hcc_label": "Chronic Kidney Disease, Moderate (Stage 3B)",
        "raf_weight_est": 0.078,
        "requires_additional_code": False,
    },
    "I50.22": {
        "icd10": "I50.22",
        "description": "Chronic systolic (congestive) heart failure",
        "hcc_v28": "HCC 226",
        "hcc_label": "Heart Failure, Except End-Stage and Acute",
        "raf_weight_est": 0.360,
        "requires_additional_code": False,
    },
    "I48.0": {
        "icd10": "I48.0",
        "description": "Paroxysmal atrial fibrillation",
        "hcc_v28": "HCC 238",
        "hcc_label": "Specified Heart Arrhythmias",
        "raf_weight_est": 0.258,
        "requires_additional_code": False,
    },
    "J44.1": {
        "icd10": "J44.1",
        "description": "Chronic obstructive pulmonary disease with (acute) exacerbation",
        "hcc_v28": "HCC 280",
        "hcc_label": "Chronic Obstructive Pulmonary Disease, Interstitial Lung Disorders, and Asthma",
        "raf_weight_est": 0.328,
        "requires_additional_code": False,
    },
    "E66.01": {
        "icd10": "E66.01",
        "description": "Morbid (severe) obesity due to excess calories",
        "hcc_v28": "HCC 48",
        "hcc_label": "Morbid Obesity",
        "raf_weight_est": 0.246,
        "requires_additional_code": True,
    },
    "Z68.41": {
        "icd10": "Z68.41",
        "description": "Body mass index [BMI] 40.0-44.9, adult",
        "hcc_v28": "HCC 48",
        "hcc_label": "Morbid Obesity (valid only with associated clinical diagnosis)",
        "raf_weight_est": 0.246,
        "requires_additional_code": False,
    },
    "I10": {
        "icd10": "I10",
        "description": "Essential (primary) hypertension",
        "hcc_v28": None,
        "hcc_label": "Non-HCC in CMS-HCC v28",
        "raf_weight_est": 0.0,
        "requires_additional_code": False,
    },
    "F33.9": {
        "icd10": "F33.9",
        "description": "Major depressive disorder, recurrent, unspecified",
        "hcc_v28": "HCC 155",
        "hcc_label": "Major Depression, Moderate or Severe, without Psychosis",
        "raf_weight_est": 0.309,
        "requires_additional_code": False,
    },
}

SIMULATE_TOOL_TIMEOUT = False


def lookup_icd10_hcc(query_term: str) -> Dict[str, Any]:
    """Look up mock ICD-10-CM code and CMS-HCC v28 mapping by ICD-10 code or clinical keyword."""
    if SIMULATE_TOOL_TIMEOUT:
        raise TimeoutError("Mock ICD-10 lookup service timed out after 3.0s")

    term = query_term.strip().upper()
    if term in MOCK_ICD10_HCC_DB:
        return {"status": "found", "matches": [MOCK_ICD10_HCC_DB[term]]}

    q_lower = query_term.strip().lower()
    # Normalize common clinical shorthand
    alias_map = {
        "hfref": "chronic systolic heart failure",
        "copd": "chronic obstructive pulmonary disease",
        "ckd": "chronic kidney disease",
        "afib": "atrial fibrillation",
        "mdd": "major depressive disorder",
    }
    expanded = alias_map.get(q_lower, q_lower)
    tokens = [t for t in expanded.replace("-", " ").split() if len(t) > 2]

    matches = []
    for rec in MOCK_ICD10_HCC_DB.values():
        haystack = f"{rec['description']} {rec['hcc_label'] or ''}".lower()
        if q_lower in haystack or (tokens and all(t in haystack for t in tokens)):
            matches.append(rec)

    if matches:
        return {"status": "found", "matches": matches}

    return {"status": "not_found", "query": query_term, "matches": []}