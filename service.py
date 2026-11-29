import json
import os
import time
from typing import Any, Dict, List, Tuple
from google import genai
from google.genai import types
from pydantic import ValidationError

from chunker import Chunk
from prompts import SYSTEM_PROMPT_V1, SYSTEM_PROMPT_V2, TOOL_PLANNER_PROMPT
from retriever import InMemoryRetriever
from schemas import ClinicalQueryResponse
import tools as tool_module

PRIMARY_MODEL = os.getenv("GEMINI_PRIMARY_MODEL", "gemini-3.5-flash-lite")
FALLBACK_MODEL = os.getenv("GEMINI_FALLBACK_MODEL", "gemini-3.1-flash-lite")


class ClinicalRAGService:
    def __init__(self, client: genai.Client, retriever: InMemoryRetriever):
        self.client = client
        self.retriever = retriever

    def _call_with_retry(
        self,
        contents: Any,
        config: types.GenerateContentConfig,
        max_retries: int = 2,
    ) -> Tuple[Any, str]:
        models_to_try = [PRIMARY_MODEL, FALLBACK_MODEL]
        last_err = None

        for model_name in models_to_try:
            for attempt in range(max_retries):
                try:
                    print(f"    [LLM] {model_name} (try {attempt + 1})...", flush=True)
                    resp = self.client.models.generate_content(
                        model=model_name,
                        contents=contents,
                        config=config,
                    )
                    return resp, model_name
                except Exception as e:
                    last_err = e
                    msg = str(e)
                    print(f"    [ERR] {model_name}: {type(e).__name__}: {msg[:140]}", flush=True)
                    is_transient = any(
                        code in msg
                        for code in ("429", "503", "504", "RESOURCE_EXHAUSTED", "UNAVAILABLE", "DEADLINE_EXCEEDED")
                    )
                    if is_transient and attempt < max_retries - 1:
                        time.sleep(2 ** (attempt + 1))
                        continue
                    break  # immediately switch to fallback model
        raise RuntimeError(f"All Gemini models failed after retries: {last_err}")

    def _accumulate_usage(self, resp: Any, totals: Dict[str, int]) -> None:
        usage = getattr(resp, "usage_metadata", None)
        if usage:
            totals["input_tokens"] += getattr(usage, "prompt_token_count", 0) or 0
            totals["output_tokens"] += getattr(usage, "candidates_token_count", 0) or 0

    def _run_tool_step(
        self, query: str, context_block: str, usage_totals: Dict[str, int]
    ) -> Tuple[List[Dict[str, Any]], List[str]]:
        """Step 1: Let the LLM invoke lookup_icd10_hcc; execute manually with timeout guard."""
        tool_prompt = f"USER QUERY:\n{query}\n\nRETRIEVED CONTEXT:\n{context_block}"
        config = types.GenerateContentConfig(
            system_instruction=TOOL_PLANNER_PROMPT,
            tools=[tool_module.lookup_icd10_hcc],
            automatic_function_calling=types.AutomaticFunctionCallingConfig(disable=True),
            temperature=0.0,
        )
        resp, _ = self._call_with_retry(tool_prompt, config)
        self._accumulate_usage(resp, usage_totals)

        tool_logs: List[Dict[str, Any]] = []
        tool_errors: List[str] = []

        function_calls = getattr(resp, "function_calls", None) or []
        for fc in function_calls:
            if fc.name == "lookup_icd10_hcc":
                args = dict(fc.args) if fc.args else {}
                try:
                    output = tool_module.lookup_icd10_hcc(**args)
                    tool_logs.append({"tool": fc.name, "args": args, "output": output})
                except TimeoutError as te:
                    err_msg = f"Tool timeout on {fc.name}({args}): {te}"
                    tool_errors.append(err_msg)
                    tool_logs.append({"tool": fc.name, "args": args, "error": err_msg})
                except Exception as exc:
                    err_msg = f"Tool failure on {fc.name}({args}): {exc}"
                    tool_errors.append(err_msg)
                    tool_logs.append({"tool": fc.name, "args": args, "error": err_msg})

        return tool_logs, tool_errors

    def parse_and_validate(
        self, raw_json: str, valid_chunk_ids: set[str]
    ) -> ClinicalQueryResponse:
        """Validates JSON syntax, Pydantic schema, AND citation grounding."""
        parsed = ClinicalQueryResponse.model_validate_json(raw_json)
        invalid_cites = [c for c in parsed.citations if c not in valid_chunk_ids]
        if invalid_cites:
            raise ValueError(
                f"Hallucinated citations not in retrieved context: {invalid_cites}. "
                f"Allowed chunk_ids: {sorted(valid_chunk_ids)}"
            )
        return parsed

    def query(
        self,
        user_query: str,
        prompt_version: str = "v2",
        top_k: int = 4,
    ) -> Dict[str, Any]:
        start_time = time.perf_counter()
        usage_totals = {"input_tokens": 0, "output_tokens": 0}

        # 1. Retrieval + Empty-Retrieval Guardrail
        hits: List[Tuple[Chunk, float]] = self.retriever.retrieve(user_query, top_k=top_k)
        if not hits:
            elapsed_ms = round((time.perf_counter() - start_time) * 1000, 1)
            refusal = ClinicalQueryResponse(
                status="refused",
                answer="Insufficient evidence in the indexed clinical/policy corpus to answer this query.",
                citations=[],
                suggested_codes=[],
                confidence=0.0,
                missing_information=["No relevant clinical note or policy chunk met similarity threshold."],
                requires_human_review=True,
                human_review_reason="Empty retrieval guardrail triggered — outside corpus scope.",
            )
            return {
                "response": refusal.model_dump(),
                "meta": {
                    "prompt_version": prompt_version,
                    "retrieved_chunks": [],
                    "tool_calls": [],
                    "repair_attempts": 0,
                    "model_used": "none (early_guardrail)",
                    "latency_ms": elapsed_ms,
                    **usage_totals,
                },
            }

        valid_chunk_ids = {c.chunk_id for c, _ in hits}
        context_block = "\n\n".join(
            f"--- CHUNK_ID: {c.chunk_id} (score={s}) ---\n{c.text}" for c, s in hits
        )

        # 2. Real Tool-Calling Loop
        tool_logs, tool_errors = self._run_tool_step(user_query, context_block, usage_totals)
        tool_block = json.dumps(tool_logs, indent=2) if tool_logs else "No tool calls made."

        # 3. Grounded Structured Synthesis + Schema Repair Loop
        sys_prompt = SYSTEM_PROMPT_V2 if prompt_version == "v2" else SYSTEM_PROMPT_V1
        synthesis_prompt = (
            f"USER QUERY:\n{user_query}\n\n"
            f"RETRIEVED CONTEXT:\n{context_block}\n\n"
            f"VERIFIED TOOL OUTPUTS:\n{tool_block}\n\n"
            f"VALID CHUNK IDS: {sorted(valid_chunk_ids)}"
        )

        synth_config = types.GenerateContentConfig(
            system_instruction=sys_prompt,
            response_mime_type="application/json",
            response_schema=ClinicalQueryResponse,
            temperature=0.0,
        )

        raw_text = ""
        model_used = PRIMARY_MODEL
        repair_attempts = 0
        validated: ClinicalQueryResponse | None = None

        for attempt in range(2):  # 1 initial pass + 1 repair pass
            prompt_to_send = synthesis_prompt
            if attempt == 1:
                repair_attempts += 1
                prompt_to_send = (
                    f"Your previous JSON output failed validation with this error:\n{last_val_err}\n\n"
                    f"Previous invalid output:\n{raw_text}\n\n"
                    f"Fix the JSON strictly using ONLY these valid chunk IDs: {sorted(valid_chunk_ids)}.\n\n"
                    f"Original request:\n{synthesis_prompt}"
                )

            resp, model_used = self._call_with_retry(prompt_to_send, synth_config)
            self._accumulate_usage(resp, usage_totals)
            raw_text = resp.text or ""

            try:
                validated = self.parse_and_validate(raw_text, valid_chunk_ids)
                break
            except (ValidationError, ValueError) as ve:
                last_val_err = str(ve)

        # Fallback structured object if repair also fails
        if validated is None:
            validated = ClinicalQueryResponse(
                status="refused",
                answer="Unable to produce a schema-verified grounded response after repair attempt.",
                citations=[],
                suggested_codes=[],
                confidence=0.0,
                missing_information=[f"Output validation failed: {last_val_err}"],
                requires_human_review=True,
                human_review_reason="Schema/citation validation failure after retry.",
            )

        # Enforce deterministic guardrails post-LLM (belt-and-suspenders)
        if tool_errors:
            validated.requires_human_review = True
            validated.missing_information.extend(tool_errors)
            validated.human_review_reason = (
                f"Tool timeout/error occurred; manual ICD-10/HCC verification required. "
                f"{validated.human_review_reason}"
            ).strip()
        if validated.confidence < 0.80 or validated.status != "answered":
            validated.requires_human_review = True

        elapsed_ms = round((time.perf_counter() - start_time) * 1000, 1)
        return {
            "response": validated.model_dump(),
            "meta": {
                "prompt_version": prompt_version,
                "retrieved_chunks": [{"chunk_id": c.chunk_id, "score": s} for c, s in hits],
                "tool_calls": tool_logs,
                "repair_attempts": repair_attempts,
                "model_used": model_used,
                "latency_ms": elapsed_ms,
                **usage_totals,
            },
        }