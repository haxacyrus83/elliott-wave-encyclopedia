#!/usr/bin/env python3
"""Hybrid deterministic + source-grounded RAG + optional Gemini API Free agent.

Deterministic structural checks, invalidation calculation, and school-isolated
knowledge retrieval always execute locally in Python first. Gemini API calls
are strictly optional, lazily imported, rate-limited, cached by SHA-256, and
verified against repository citations to catch hallucinated or cross-school claims.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import sys
import time
from pathlib import Path
from typing import Any, Callable

ROOT_DIR = Path(__file__).resolve().parents[1]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from tools.elliott_structural_pipeline import run_structural_pipeline
from tools.knowledge_index import build_knowledge_index, search_knowledge, verify_citations
from tools.recursive_multidegree import validate_recursive_wave_tree
from tools.rule_engine import evaluate_rule
from tools.runtime_logging import redact_secrets, reproducibility_manifest

RULE_ID_RE = re.compile(r"\b(?:CLASSIC|NEOWAVE)_[A-Z0-9_]+\b")


class GeminiQuotaGuard:
    """Protects free-tier Gemini API usage with call caps and backoff retries."""

    def __init__(
        self,
        max_live_calls: int = 10,
        min_interval_seconds: float = 0.0,
        max_retries: int = 2,
        sleep_fn: Callable[[float], None] = time.sleep,
    ) -> None:
        self.max_live_calls = max_live_calls
        self.min_interval_seconds = min_interval_seconds
        self.max_retries = max_retries
        self.sleep_fn = sleep_fn
        self.live_calls = 0
        self._last_call_ts = 0.0

    def execute(self, fn: Callable[[], str]) -> str:
        if self.live_calls >= self.max_live_calls:
            raise RuntimeError(f"GeminiQuotaGuard: max_live_calls ({self.max_live_calls}) reached")
        if self.min_interval_seconds > 0 and self._last_call_ts > 0:
            elapsed = time.monotonic() - self._last_call_ts
            if elapsed < self.min_interval_seconds:
                self.sleep_fn(self.min_interval_seconds - elapsed)

        last_exc: Exception | None = None
        for attempt in range(self.max_retries + 1):
            try:
                self.live_calls += 1
                self._last_call_ts = time.monotonic()
                return fn()
            except Exception as exc:
                last_exc = exc
                msg = str(exc).lower()
                is_transient = ("429" in msg) or ("rate" in msg) or ("resource_exhausted" in msg) or ("503" in msg)
                if not is_transient or attempt >= self.max_retries:
                    raise
                self.sleep_fn(float(2 ** attempt))
        raise RuntimeError(str(last_exc))


def _cache_key(payload: dict[str, Any]) -> str:
    raw = json.dumps(payload, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def _load_cache(cache_path: Path | None) -> dict[str, Any]:
    if cache_path and cache_path.is_file():
        try:
            data = json.loads(cache_path.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                return data
        except Exception:
            pass
    return {}


def _save_cache(cache_path: Path | None, cache: dict[str, Any]) -> None:
    if cache_path is None:
        return
    cache_path.parent.mkdir(parents=True, exist_ok=True)
    tmp = cache_path.with_name(f".{cache_path.name}.{os.getpid()}.tmp")
    tmp.write_text(json.dumps(redact_secrets(cache), ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(cache_path)


def _extract_citations(text: str) -> tuple[list[str], list[str]]:
    pattern = re.compile(
        r"(?<![A-Za-z0-9_])"
        r"(?:[0-9]{2}\s-\s[^,\[\]`\"'\n]+?\.md"
        r"|Elliott Wave Encyclopedia FA\.md"
        r"|README\.md)"
        r"(?=\s|[`\"',.;:)\]}]|$)"
    )
    paths = sorted(set(pattern.findall(text)))
    rules = sorted(set(RULE_ID_RE.findall(text)))
    return paths, rules


def _default_gemini_caller(
    prompt: str,
    system_prompt: str,
    model_name: str,
    api_key: str,
    structured_json: bool = False,
) -> str:
    from google import genai
    from google.genai import types

    client = genai.Client(api_key=api_key)
    cfg_kwargs: dict[str, Any] = {
        "system_instruction": system_prompt,
        "temperature": 0.1,
    }
    if structured_json:
        cfg_kwargs["response_mime_type"] = "application/json"
    response = client.models.generate_content(
        model=model_name,
        contents=prompt,
        config=types.GenerateContentConfig(**cfg_kwargs),
    )
    return (response.text or "").strip()


def run_hybrid_research_agent(
    question: str,
    root: Path = ROOT_DIR,
    school: str | None = None,
    bars: list[dict[str, Any]] | None = None,
    threshold_pct: float = 3.0,
    top_k: int = 5,
    use_gemini: bool = False,
    model_name: str = "gemini-3.5-flash-lite",
    api_key: str | None = None,
    cache_path: Path | None = None,
    gemini_caller: Callable[[str, str, str, str], str] | None = None,
    quota_guard: GeminiQuotaGuard | None = None,
    structured_json: bool = False,
) -> dict[str, Any]:
    t0 = time.monotonic()
    if not isinstance(question, str) or not question.strip():
        raise ValueError("question must be a non-empty string")
    if school is not None and school not in ("CLASSICAL", "NEOWAVE"):
        raise ValueError("school must be CLASSICAL, NEOWAVE, or None")

    root = Path(root).resolve()
    chunks = build_knowledge_index(root)
    hits = search_knowledge(chunks, question, school=school, strict_school=False, top_k=top_k)

    structural: dict[str, Any] | None = None
    if bars is not None:
        profiles = [school] if school else ["CLASSICAL", "NEOWAVE"]
        structural = run_structural_pipeline({
            "bars": bars,
            "threshold_pct": threshold_pct,
            "school_profiles": profiles,
        })

    compact_sources = [
        {
            "source_path": h["source_path"],
            "section_title": h["section_title"],
            "line_range": [h["line_start"], h["line_end"]],
            "school": h["school"],
            "rule_ids": h["rule_ids"],
            "score": h["score"],
            "excerpt": h["text"][:900],
        }
        for h in hits
    ]

    compact_structural = None
    if structural is not None:
        compact_structural = {
            "status": structural["status"],
            "data_quality_status": structural["data_quality"]["status"],
            "monowave_count": (structural.get("monowaves") or {}).get("monowave_count"),
            "active_scenarios": [
                {
                    "scenario_id": s["scenario_id"],
                    "rank": s.get("rank"),
                    "school": s["school"],
                    "pattern": s["pattern"],
                    "hard_rule_summary": s["hard_rule_summary"],
                    "invalidation": s["invalidation"],
                }
                for s in structural.get("scenarios", [])[:6]
            ],
            "rejected_count": len(structural.get("rejected_scenarios", [])),
        }

    system_prompt = (
        "You are an Elliott Wave & NEoWave Research Agent. Rely ONLY on the retrieved encyclopedia "
        "excerpts and deterministic Python pipeline output. Keep CLASSICAL and NEOWAVE strictly "
        "separate. Never invent rule IDs, citations, prices, or confidence percentages. "
        "Cite exact markdown filenames and rule IDs. State UNKNOWN when evidence is insufficient."
    )
    if structured_json:
        system_prompt += (
            " Return valid JSON with keys: school, summary, cited_paths, cited_rule_ids, "
            "invalidation_levels, uncertainty_notes."
        )

    prompt_payload = {
        "question": question,
        "school_filter": school or "BOTH_SEPARATED",
        "retrieved_sources": compact_sources,
        "deterministic_pipeline": compact_structural,
    }
    prompt_text = json.dumps(prompt_payload, ensure_ascii=False, indent=2)

    key = _cache_key({
        "model": model_name,
        "structured_json": structured_json,
        "system": system_prompt,
        "prompt": prompt_payload,
    })
    cache = _load_cache(cache_path)

    llm_mode = "OFFLINE_DETERMINISTIC_ONLY"
    cache_hit = False
    answer_text = ""
    guard_error: str | None = None

    if use_gemini:
        if key in cache:
            answer_text = cache[key]["answer"]
            llm_mode = "GEMINI_CACHE_HIT"
            cache_hit = True
        else:
            resolved_key = api_key or os.environ.get("GEMINI_API_KEY")
            if not resolved_key:
                llm_mode = "GEMINI_SKIPPED_NO_API_KEY"
            else:
                guard = quota_guard or GeminiQuotaGuard()
                try:
                    if gemini_caller is not None:
                        answer_text = guard.execute(
                            lambda: gemini_caller(prompt_text, system_prompt, model_name, resolved_key)
                        )
                    else:
                        answer_text = guard.execute(
                            lambda: _default_gemini_caller(
                                prompt_text, system_prompt, model_name, resolved_key, structured_json=structured_json
                            )
                        )
                    llm_mode = "GEMINI_API_LIVE"
                    cache[key] = {"model": model_name, "answer": answer_text}
                    _save_cache(cache_path, cache)
                except Exception as exc:
                    guard_error = str(exc)
                    llm_mode = "GEMINI_QUOTA_OR_API_FALLBACK"

    if not answer_text:
        cited_list = ", ".join(sorted({s["source_path"] for s in compact_sources})) or "NONE"
        answer_text = (
            f"Deterministic & RAG Summary (Offline Mode | School={school or 'CLASSICAL+NEOWAVE'}): "
            f"Retrieved {len(compact_sources)} grounded source excerpts from [{cited_list}]."
        )
        if compact_structural:
            answer_text += (
                f" Structural pipeline status={compact_structural['status']}, "
                f"active_scenarios={len(compact_structural['active_scenarios'])}, "
                f"rejected={compact_structural['rejected_count']}."
            )

    structured_parsed = None
    structured_schema_valid: bool | None = None
    if structured_json:
        try:
            structured_parsed = json.loads(answer_text)
            required_keys = {"school", "summary", "cited_paths", "cited_rule_ids"}
            structured_schema_valid = isinstance(structured_parsed, dict) and required_keys <= set(structured_parsed)
        except Exception:
            structured_parsed = None
            structured_schema_valid = False

    cited_paths, cited_rules = _extract_citations(answer_text)
    if isinstance(structured_parsed, dict):
        cited_paths = sorted(set(cited_paths) | {str(x) for x in structured_parsed.get("cited_paths", []) if isinstance(x, str)})
        cited_rules = sorted(set(cited_rules) | {str(x) for x in structured_parsed.get("cited_rule_ids", []) if isinstance(x, str)})

    citation_audit = verify_citations(root, cited_paths, cited_rules, expected_school=school)
    latency_ms = round((time.monotonic() - t0) * 1000.0, 2)

    return {
        "question": question,
        "school": school or "BOTH_SEPARATED",
        "llm_mode": llm_mode,
        "cache_hit": cache_hit,
        "guard_error": guard_error,
        "answer": answer_text,
        "structured_answer": structured_parsed,
        "structured_schema_valid": structured_schema_valid,
        "retrieved_sources": compact_sources,
        "deterministic_pipeline": structural,
        "citation_audit": citation_audit,
        "telemetry": {
            "latency_ms": latency_ms,
            "retrieved_count": len(compact_sources),
            "cache_hit": cache_hit,
        },
        "manifest": reproducibility_manifest(
            root,
            data_hash=(structural or {}).get("data_snapshot", {}).get("bar_data_hash"),
            model_name=model_name if use_gemini else None,
        ),
    }


def critique_analyst_count(
    analyst_claim: dict[str, Any],
    root: Path = ROOT_DIR,
) -> dict[str, Any]:
    """Deterministic training/validation critique for analyst wave counts and hierarchies."""
    school = analyst_claim.get("school")
    if school not in ("CLASSICAL", "NEOWAVE"):
        return {"status": "UNKNOWN", "reason": "analyst_claim.school must be CLASSICAL or NEOWAVE"}

    chunks = build_knowledge_index(root)

    # Mode 1: Specific rule claim evaluation
    if "rule_id" in analyst_claim and "payload" in analyst_claim:
        res = evaluate_rule(analyst_claim["rule_id"], analyst_claim["payload"], school=school, root=root)
        guidance = search_knowledge(chunks, f"{school} {analyst_claim['rule_id']}", school=school, top_k=3)
        return {
            "status": res["status"],
            "school": school,
            "rule_evaluation": res,
            "grounded_references": [{"source_path": g["source_path"], "section_title": g["section_title"]} for g in guidance],
        }

    # Mode 2: Recursive multidegree monowave tree evaluation
    if "monowaves" in analyst_claim and "groups" in analyst_claim:
        tree_res = validate_recursive_wave_tree(analyst_claim["monowaves"], analyst_claim["groups"])
        guidance = search_knowledge(chunks, f"{school} multidegree impulse subdivision", school=school, top_k=3)
        return {
            "status": tree_res["status"],
            "school": school,
            "recursive_tree": tree_res,
            "grounded_references": [{"source_path": g["source_path"], "section_title": g["section_title"]} for g in guidance],
        }

    # Mode 3: OHLCV bars + claimed_pattern
    bars = analyst_claim.get("bars")
    claimed_pattern = analyst_claim.get("claimed_pattern")
    if not isinstance(bars, list) or not bars:
        return {"status": "UNKNOWN", "reason": "bars or (monowaves, groups) required for deterministic critique"}

    pipe = run_structural_pipeline({"bars": bars, "school_profiles": [school]})
    if pipe["status"] in ("FAIL", "UNKNOWN"):
        return {"status": pipe["status"], "feedback": "Data gate blocked evaluation", "pipeline": pipe}

    active = pipe["scenarios"]
    rejected = pipe["rejected_scenarios"]
    matching_active = [s for s in active if s["pattern"] == claimed_pattern]
    matching_rejected = [s for s in rejected if s["pattern"] == claimed_pattern]
    guidance = search_knowledge(chunks, f"{school} {claimed_pattern or ''} invalidation", school=school, top_k=3)

    return {
        "status": "FAIL" if matching_rejected and not matching_active else ("PASS" if matching_active else "UNKNOWN"),
        "school": school,
        "claimed_pattern": claimed_pattern,
        "matching_active_count": len(matching_active),
        "matching_rejected_count": len(matching_rejected),
        "alternatives_available": [s["pattern"] for s in active],
        "invalidation_levels": matching_active[0]["invalidation"] if matching_active else [],
        "grounded_references": [{"source_path": g["source_path"], "section_title": g["section_title"]} for g in guidance],
    }


def main() -> None:
    try:
        obj = json.load(sys.stdin)
        res = run_hybrid_research_agent(
            question=obj["question"],
            root=ROOT_DIR,
            school=obj.get("school"),
            bars=obj.get("bars"),
            threshold_pct=obj.get("threshold_pct", 3.0),
            use_gemini=bool(obj.get("use_gemini", False)),
            model_name=obj.get("model_name", "gemini-3.5-flash-lite"),
            structured_json=bool(obj.get("structured_json", False)),
        )
        print(json.dumps(res, ensure_ascii=False, indent=2))
    except Exception as exc:
        print(json.dumps({"status": "UNKNOWN", "reason": str(exc)}, ensure_ascii=False, indent=2))
        raise SystemExit(2)


if __name__ == "__main__":
    main()
