#!/usr/bin/env python3
"""Hybrid deterministic + source-grounded RAG + optional Gemini API Free agent.

Deterministic structural checks, invalidation calculation, and school-isolated
knowledge retrieval always execute locally in Python first. Gemini API calls
are strictly optional, lazily imported, cached by SHA-256, and verified against
repository citations to catch hallucinated chapters or rule IDs.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import sys
from pathlib import Path
from typing import Any, Callable

ROOT_DIR = Path(__file__).resolve().parents[1]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from tools.elliott_structural_pipeline import run_structural_pipeline
from tools.knowledge_index import build_knowledge_index, search_knowledge, verify_citations

RULE_ID_RE = re.compile(r"\b(?:CLASSIC|NEOWAVE)_[A-Z0-9_]+\b")
MD_CITE_RE = re.compile(r"""(?:\b[0-9]{2}\s-\s[^,\]`\n"']+?\.md|Elliott Wave Encyclopedia FA\.md|README\.md)""")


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
    cache_path.write_text(json.dumps(cache, ensure_ascii=False, indent=2), encoding="utf-8")


def _extract_citations(text: str) -> tuple[list[str], list[str]]:
    pattern = re.compile(
        r"(?<![A-Za-z0-9_])"
        r"(?:[0-9]{2}\s-\s[^,\[\]`\"'\n]+?\.md"
        r"|Elliott Wave Encyclopedia FA\.md"
        r"|README\.md)"
        r"(?=\s|[,.;:)\]}]|$)"
    )

    paths = sorted(set(pattern.findall(text)))
    rules = sorted(set(RULE_ID_RE.findall(text)))
    return paths, rules


def _default_gemini_caller(prompt: str, system_prompt: str, model_name: str, api_key: str) -> str:
    from google import genai
    from google.genai import types

    client = genai.Client(api_key=api_key)
    response = client.models.generate_content(
        model=model_name,
        contents=prompt,
        config=types.GenerateContentConfig(
            system_instruction=system_prompt,
            temperature=0.1,
        ),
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
) -> dict[str, Any]:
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
    prompt_payload = {
        "question": question,
        "school_filter": school or "BOTH_SEPARATED",
        "retrieved_sources": compact_sources,
        "deterministic_pipeline": compact_structural,
    }
    prompt_text = json.dumps(prompt_payload, ensure_ascii=False, indent=2)

    key = _cache_key({"model": model_name, "system": system_prompt, "prompt": prompt_payload})
    cache = _load_cache(cache_path)

    llm_mode = "OFFLINE_DETERMINISTIC_ONLY"
    cache_hit = False
    answer_text = ""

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
                caller = gemini_caller or _default_gemini_caller
                answer_text = caller(prompt_text, system_prompt, model_name, resolved_key)
                llm_mode = "GEMINI_API_LIVE"
                cache[key] = {"model": model_name, "answer": answer_text}
                _save_cache(cache_path, cache)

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

    cited_paths, cited_rules = _extract_citations(answer_text)
    citation_audit = verify_citations(root, cited_paths, cited_rules)

    return {
        "question": question,
        "school": school or "BOTH_SEPARATED",
        "llm_mode": llm_mode,
        "cache_hit": cache_hit,
        "answer": answer_text,
        "retrieved_sources": compact_sources,
        "deterministic_pipeline": structural,
        "citation_audit": citation_audit,
    }


def critique_analyst_count(
    analyst_claim: dict[str, Any],
    root: Path = ROOT_DIR,
) -> dict[str, Any]:
    """Deterministic training-mode critique for supervised analyst wave counts."""
    school = analyst_claim.get("school")
    if school not in ("CLASSICAL", "NEOWAVE"):
        return {"status": "UNKNOWN", "reason": "analyst_claim.school must be CLASSICAL or NEOWAVE"}
    bars = analyst_claim.get("bars")
    claimed_pattern = analyst_claim.get("claimed_pattern")
    if not isinstance(bars, list) or not bars:
        return {"status": "UNKNOWN", "reason": "bars required for deterministic critique"}

    pipe = run_structural_pipeline({"bars": bars, "school_profiles": [school]})
    if pipe["status"] in ("FAIL", "UNKNOWN"):
        return {"status": pipe["status"], "feedback": "Data gate blocked evaluation", "pipeline": pipe}

    active = pipe["scenarios"]
    rejected = pipe["rejected_scenarios"]
    matching_active = [s for s in active if s["pattern"] == claimed_pattern]
    matching_rejected = [s for s in rejected if s["pattern"] == claimed_pattern]

    chunks = build_knowledge_index(root)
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
        )
        print(json.dumps(res, ensure_ascii=False, indent=2))
    except Exception as exc:
        print(json.dumps({"status": "UNKNOWN", "reason": str(exc)}, ensure_ascii=False, indent=2))
        raise SystemExit(2)


if __name__ == "__main__":
    main()
