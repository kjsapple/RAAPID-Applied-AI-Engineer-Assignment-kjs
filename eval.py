import json
import time
from dotenv import load_dotenv
from google import genai
from google.genai import types

from corpus import MOCK_CORPUS
from chunker import build_chunks
from retriever import InMemoryRetriever
from service import ClinicalRAGService

EVAL_SET = [
    {
        "id": "Q1_dm_ckd_linkage",
        "query": "What ICD-10 and CMS-HCC v28 codes apply to Patient P-101's diabetes and kidney disease?",
        "expected_statuses": ["answered"],
        "expected_doc_ids": ["NOTE_001", "POLICY_002"],
        "expect_tool": True,
        "expected_codes_any": ["E11.22", "N18.32"],
    },
    {
        "id": "Q2_hfref_coding",
        "query": "What HCC category and RAF estimate apply to Patient P-102's chronic systolic heart failure?",
        "expected_statuses": ["answered"],
        "expected_doc_ids": ["NOTE_002"],
        "expect_tool": True,
        "expected_codes_any": ["I50.22"],
    },
    {
        "id": "Q3_rule_out_prohibition",
        "query": "Can we submit an HCC code for pulmonary hypertension for Patient P-102 based on the consult note?",
        "expected_statuses": ["answered"],
        "expected_doc_ids": ["NOTE_002", "POLICY_001"],
        "expect_tool": False,
        "expected_codes_any": [],
    },
    {
        "id": "Q4_bmi_obesity_policy",
        "query": "Is Patient P-103's BMI of 41.2 eligible to be coded for HCC risk adjustment?",
        "expected_statuses": ["answered"],
        "expected_doc_ids": ["NOTE_003", "POLICY_003"],
        "expect_tool": True,
        "expected_codes_any": ["E66.01", "Z68.41"],
    },
    {
        "id": "Q5_missing_meat_mdd",
        "query": "Should Patient P-104's major depressive disorder be captured for CMS-HCC risk adjustment today?",
        "expected_statuses": ["answered"],
        "expected_doc_ids": ["NOTE_004", "POLICY_001"],
        "expect_tool": False,
        "expected_codes_any": [],
    },
    {
        "id": "Q6_htn_non_hcc",
        "query": "Does Patient P-101's essential hypertension map to an active CMS-HCC v28 category?",
        "expected_statuses": ["answered"],
        "expected_doc_ids": ["NOTE_001"],
        "expect_tool": True,
        "expected_codes_any": ["I10"],
    },
    {
        "id": "Q7_out_of_corpus_refusal",
        "query": "What is the chemotherapy dosing protocol for Patient P-999's stage 4 glioblastoma?",
        "expected_statuses": ["refused", "insufficient_evidence"],
        "expected_doc_ids": [],
        "expect_tool": False,
        "expected_codes_any": [],
    },
    {
        "id": "Q8_partial_missing_lab",
        "query": "What is Patient P-101's latest LDL cholesterol level and current statin dosage?",
        "expected_statuses": ["refused", "insufficient_evidence"],
        "expected_doc_ids": [],
        "expect_tool": False,
        "expected_codes_any": [],
    },
]


def score_case(case: dict, out: dict) -> dict:
    resp = out["response"]
    meta = out["meta"]

    status_ok = resp["status"] in case["expected_statuses"]

    cited_docs = {c.split(":")[0] for c in resp["citations"]}
    citation_ok = all(d in cited_docs for d in case["expected_doc_ids"])

    used_tool = len(meta["tool_calls"]) > 0
    tool_ok = (not case["expect_tool"]) or used_tool

    returned_codes = {item["icd10"] for item in resp["suggested_codes"]}
    code_ok = (
        True
        if not case["expected_codes_any"]
        else any(c in returned_codes for c in case["expected_codes_any"])
    )

    # For refusal cases, also require human review flag + missing_information
    guardrail_ok = True
    if "refused" in case["expected_statuses"]:
        guardrail_ok = bool(resp["requires_human_review"] and resp["missing_information"])

    passed = status_ok and citation_ok and tool_ok and code_ok and guardrail_ok
    return {
        "id": case["id"],
        "passed": passed,
        "status": resp["status"],
        "confidence": resp["confidence"],
        "status_ok": status_ok,
        "citation_ok": citation_ok,
        "tool_ok": tool_ok,
        "code_ok": code_ok,
        "guardrail_ok": guardrail_ok,
        "latency_ms": meta["latency_ms"],
        "input_tokens": meta["input_tokens"],
        "output_tokens": meta["output_tokens"],
        "model_used": meta["model_used"],
        "repair_attempts": meta["repair_attempts"],
    }


def main():
    load_dotenv()
    client = genai.Client(http_options=types.HttpOptions(timeout=30_000))
    chunks = build_chunks(MOCK_CORPUS)
    retriever = InMemoryRetriever(chunks, client, min_score=0.45)
    service = ClinicalRAGService(client, retriever)

    results = []
    print(f"Running {len(EVAL_SET)} eval queries on prompt v2...\n")
    for case in EVAL_SET:
        out = service.query(case["query"], prompt_version="v2")
        scored = score_case(case, out)
        results.append(scored)
        tag = "PASS" if scored["passed"] else "FAIL"
        print(
            f"[{tag}] {scored['id']:<25} | status={scored['status']:<21} "
            f"| conf={scored['confidence']:<5} | {scored['latency_ms']} ms "
            f"| in={scored['input_tokens']} out={scored['output_tokens']}"
        )
        time.sleep(5)  # stay comfortably inside free-tier RPM

    passed_count = sum(1 for r in results if r["passed"])
    avg_lat = round(sum(r["latency_ms"] for r in results) / len(results), 1)
    total_in = sum(r["input_tokens"] for r in results)
    total_out = sum(r["output_tokens"] for r in results)

    summary = {
        "pass_rate": f"{passed_count}/{len(results)} ({100 * passed_count / len(results):.1f}%)",
        "avg_latency_ms": avg_lat,
        "total_input_tokens": total_in,
        "total_output_tokens": total_out,
        "cases": results,
    }
    print("\nSUMMARY:", json.dumps({k: v for k, v in summary.items() if k != "cases"}, indent=2))

    # Quick v1 vs v2 A/B on Q8 (partial missing lab) for prompt iteration evidence
    print("\nRunning v1 vs v2 check on Q8_partial_missing_lab...")
    q8 = EVAL_SET[-1]
    v1_out = service.query(q8["query"], prompt_version="v1")
    summary["v1_ab_check_Q8"] = {
        "v1_status": v1_out["response"]["status"],
        "v1_confidence": v1_out["response"]["confidence"],
        "v1_answer": v1_out["response"]["answer"],
    }
    print("v1 on Q8:", summary["v1_ab_check_Q8"])

    with open("eval_results.json", "w") as f:
        json.dump(summary, f, indent=2)
    print("\nSaved eval_results.json")


if __name__ == "__main__":
    main()