#!/usr/bin/env python3
"""Source-grounded Markdown + Rule Registry indexer and consistency auditor.

Zero external API or paid model required. Preserves chapter provenance,
strictly separates Classical and NEoWave knowledge, and audits unpinned
sources and unimplemented rule IDs.
"""
from __future__ import annotations

import json
import math
import re
import sys
from collections import Counter
from pathlib import Path
from typing import Any

TOKEN_RE = re.compile(r"[\w\u0600-\u06FF]+", re.UNICODE)
RULE_ID_RE = re.compile(r"\b(?:CLASSIC|NEOWAVE)_[A-Z0-9_]+\b")
HEADING_RE = re.compile(r"^(#{1,3})\s+(.+?)\s*$")

NEOWAVE_CHAPTER_PREFIXES = (
    "18 -", "51 -", "55 -", "56 -", "57 -", "58 -", "59 -", "60 -",
    "61 -", "62 -", "63 -", "64 -", "65 -", "66 -", "67 -", "77 -", "78 -",
)
CLASSICAL_CHAPTER_PREFIXES = (
    "04 -", "05 -", "06 -", "07 -", "37 -", "38 -", "39 -", "42 -",
)


def _tokenize(text: str) -> list[str]:
    words = [w.lower() for w in TOKEN_RE.findall(text)]
    grams: list[str] = []
    for w in words:
        grams.append(w)
        if len(w) >= 4:
            grams.extend(w[i : i + 3] for i in range(len(w) - 2))
    return grams


def classify_markdown_school(rel_path: str) -> str:
    name = Path(rel_path).name
    if name.startswith(NEOWAVE_CHAPTER_PREFIXES) or ("NEoWave" in name and "Classical" not in name):
        return "NEOWAVE"
    if name.startswith(CLASSICAL_CHAPTER_PREFIXES):
        return "CLASSICAL"
    return "GENERAL"


def build_knowledge_index(root: Path) -> list[dict[str, Any]]:
    root = root.resolve()
    chunks: list[dict[str, Any]] = []
    chunk_counter = 0

    for md_path in sorted(root.glob("*.md")):
        lines = md_path.read_text(encoding="utf-8", errors="replace").splitlines()
        rel = md_path.name
        school = classify_markdown_school(rel)

        section = rel
        buf: list[str] = []
        start_line = 1

        def flush(end_line: int) -> None:
            nonlocal chunk_counter, buf
            text = "\n".join(buf).strip()
            if not text:
                buf = []
                return
            chunk_counter += 1
            chunks.append({
                "chunk_id": f"MD_{chunk_counter:04d}",
                "source_type": "MARKDOWN",
                "source_path": rel,
                "section_title": section,
                "line_start": start_line,
                "line_end": end_line,
                "school": school,
                "rule_ids": sorted(set(RULE_ID_RE.findall(text))),
                "text": text,
            })
            buf = []

        for idx, line in enumerate(lines, start=1):
            m = HEADING_RE.match(line)
            if m:
                flush(idx - 1)
                section = m.group(2).strip()
                start_line = idx
                buf = [line]
            else:
                buf.append(line)
                if sum(len(x) + 1 for x in buf) >= 1400 and line.strip() == "":
                    flush(idx)
                    start_line = idx + 1
        flush(len(lines))

    reg_path = root / "rules" / "elliott_rules.v1.json"
    if reg_path.exists():
        reg = json.loads(reg_path.read_text(encoding="utf-8"))
        for rule in reg.get("rules", []):
            chunk_counter += 1
            text = json.dumps(rule, ensure_ascii=False, indent=2)
            chunks.append({
                "chunk_id": f"RULE_{chunk_counter:04d}",
                "source_type": "RULE_REGISTRY",
                "source_path": "rules/elliott_rules.v1.json",
                "section_title": rule["rule_id"],
                "line_start": 1,
                "line_end": 1,
                "school": rule["school"],
                "rule_ids": [rule["rule_id"]],
                "verification_status": rule["verification_status"],
                "text": text,
            })
    return chunks


def search_knowledge(
    chunks: list[dict[str, Any]],
    query: str,
    school: str | None = None,
    strict_school: bool = False,
    top_k: int = 5,
) -> list[dict[str, Any]]:
    if school is not None and school not in ("CLASSICAL", "NEOWAVE"):
        raise ValueError("school must be CLASSICAL, NEOWAVE, or None")
    q_tokens = _tokenize(query)
    if not q_tokens:
        return []

    filtered = []
    for c in chunks:
        if school is None:
            filtered.append(c)
        elif strict_school and c["school"] == school:
            filtered.append(c)
        elif (not strict_school) and c["school"] in (school, "GENERAL"):
            filtered.append(c)

    if not filtered:
        return []

    doc_tokens = [_tokenize(c["text"] + " " + c["section_title"]) for c in filtered]
    n_docs = len(filtered)
    df: Counter[str] = Counter()
    for toks in doc_tokens:
        df.update(set(toks))
    avg_len = sum(len(t) for t in doc_tokens) / max(n_docs, 1)
    q_counts = Counter(q_tokens)

    scored: list[tuple[float, dict[str, Any]]] = []
    k1, b = 1.5, 0.75
    for c, toks in zip(filtered, doc_tokens):
        tf = Counter(toks)
        dl = len(toks) or 1
        score = 0.0
        for term, qf in q_counts.items():
            if term not in tf:
                continue
            idf = math.log((n_docs - df[term] + 0.5) / (df[term] + 0.5) + 1.0)
            freq = tf[term]
            score += idf * ((freq * (k1 + 1)) / (freq + k1 * (1 - b + b * dl / avg_len))) * qf
        if score > 0:
            scored.append((score, c))

    scored.sort(key=lambda x: x[0], reverse=True)
    return [{"score": round(s, 4), **c} for s, c in scored[:top_k]]


def verify_citations(
    root: Path,
    cited_paths: list[str],
    cited_rule_ids: list[str],
) -> dict[str, Any]:
    root = root.resolve()
    reg = json.loads((root / "rules" / "elliott_rules.v1.json").read_text(encoding="utf-8"))
    valid_rules = {r["rule_id"] for r in reg.get("rules", [])}
    valid_md = {p.name for p in root.glob("*.md")} | {"rules/elliott_rules.v1.json", "rules/elliott_rules.schema.json"}

    missing_paths = [p for p in cited_paths if p not in valid_md and not (root / p).is_file()]
    missing_rules = [r for r in cited_rule_ids if r not in valid_rules]
    return {
        "status": "FAIL" if (missing_paths or missing_rules) else "PASS",
        "hallucinated_paths": missing_paths,
        "hallucinated_rule_ids": missing_rules,
    }


def audit_knowledge_consistency(root: Path) -> dict[str, Any]:
    root = root.resolve()
    reg = json.loads((root / "rules" / "elliott_rules.v1.json").read_text(encoding="utf-8"))
    rules = reg.get("rules", [])
    tool_texts = {
        p.name: p.read_text(encoding="utf-8", errors="replace")
        for p in sorted((root / "tools").glob("*.py"))
    }
    combined_tools = "\n".join(tool_texts.values())

    unpinned_rules = []
    unimplemented_rules = []
    by_status: Counter[str] = Counter()
    for r in rules:
        rid = r["rule_id"]
        by_status[r["verification_status"]] += 1
        src_text = f"{r['source_profile']} {r['source_locator']}".lower()
        if "to_be_pinned" in src_text or "to pin" in src_text or "to be pinned" in src_text:
            unpinned_rules.append(rid)
        if rid not in combined_tools:
            unimplemented_rules.append(rid)

    md_files = sorted(root.glob("*.md"))
    return {
        "markdown_chapter_count": len(md_files),
        "total_registry_rules": len(rules),
        "verification_breakdown": dict(by_status),
        "unpinned_source_rules": unpinned_rules,
        "unimplemented_or_untagged_tool_rule_ids": unimplemented_rules,
    }


def main() -> None:
    root = Path(sys.argv[1]) if len(sys.argv) > 1 else Path.cwd()
    chunks = build_knowledge_index(root)
    audit = audit_knowledge_consistency(root)
    print(json.dumps({"indexed_chunks": len(chunks), "audit": audit}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
