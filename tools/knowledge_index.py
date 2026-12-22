#!/usr/bin/env python3
"""Source-grounded Markdown + Rule Registry indexer and consistency auditor.

Zero external API or paid model required. Preserves chapter provenance,
strictly separates Classical and NEoWave knowledge, expands Persian/English
domain terms using Chapter 50, persists/reloads index artifacts, and audits
cross-school citation leakage, unpinned sources, and unimplemented rule IDs.
"""
from __future__ import annotations

import hashlib
import json
import math
import os
import re
import sys
from collections import Counter
from pathlib import Path
from typing import Any

ROOT_DIR = Path(__file__).resolve().parents[1]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

TOKEN_RE = re.compile(r"[\w\u0600-\u06FF]+", re.UNICODE)
RULE_ID_RE = re.compile(r"\b(?:CLASSIC|NEOWAVE)_[A-Z0-9_]+\b")
HEADING_RE = re.compile(r"^(#{1,3})\s+(.+?)\s*$")
TABLE_ROW_RE = re.compile(r"^\|\s*([^|]+?)\s*\|\s*([^|]+?)\s*\|")

NEOWAVE_CHAPTER_PREFIXES = (
    "18 -", "51 -", "55 -", "56 -", "57 -", "58 -", "59 -", "60 -",
    "61 -", "62 -", "63 -", "64 -", "65 -", "66 -", "67 -", "77 -", "78 -",
)
CLASSICAL_CHAPTER_PREFIXES = (
    "04 -", "05 -", "06 -", "07 -", "37 -", "38 -", "39 -", "42 -",
)

CORE_BILINGUAL_SYNONYMS: dict[str, tuple[str, ...]] = {
    "impulse": ("ایمپالس", "موج شتابدار", "جنبشی"),
    "diagonal": ("مورب", "قطری", "دیاگونال"),
    "zigzag": ("زیگزاگ",),
    "flat": ("تخت", "فلت"),
    "triangle": ("مثلث",),
    "overlap": ("همپوشانی", "تداخل"),
    "invalidation": ("ابطال", "نقض"),
    "degree": ("درجه",),
    "monowave": ("مونوموج", "تک موج"),
    "diametric": ("دیامتریک",),
    "symmetrical": ("متقارن",),
    "neutral": ("خنثی",),
    "retracement": ("اصلاح", "بازگشت"),
}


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


def load_bilingual_glossary(root: Path = ROOT_DIR) -> dict[str, tuple[str, ...]]:
    glossary: dict[str, set[str]] = {k: set(v) for k, v in CORE_BILINGUAL_SYNONYMS.items()}
    for k, vals in CORE_BILINGUAL_SYNONYMS.items():
        for v in vals:
            glossary.setdefault(v, set()).add(k)

    g_path = Path(root) / "50 - Bilingual Elliott Glossary.md"
    if g_path.is_file():
        for line in g_path.read_text(encoding="utf-8", errors="replace").splitlines():
            m = TABLE_ROW_RE.match(line.strip())
            if not m:
                continue
            left, right = m.group(1).strip().lower(), m.group(2).strip().lower()
            if not left or not right or left.startswith("---") or "english" in left or "اصطلاح" in left:
                continue
            glossary.setdefault(left, set()).add(right)
            glossary.setdefault(right, set()).add(left)
    return {k: tuple(sorted(v)) for k, v in glossary.items()}


def expand_bilingual_query(query: str, glossary: dict[str, tuple[str, ...]] | None = None) -> str:
    gloss = glossary or load_bilingual_glossary(ROOT_DIR)
    q_low = query.lower()
    expansions: list[str] = []
    for term, synonyms in gloss.items():
        if len(term) < 3:
            continue
        if re.search(r"(?<![\w\u0600-\u06FF])" + re.escape(term) + r"(?![\w\u0600-\u06FF])", q_low):
            expansions.extend(synonyms)
    if not expansions:
        return query
    return query + " " + " ".join(sorted(set(expansions)))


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


_INDEX_CACHE: dict[str, tuple[tuple[Any, ...], list[dict[str, Any]]]] = {}


def _index_fingerprint(root: Path) -> tuple[Any, ...]:
    root = root.resolve()
    entries: list[tuple[str, int, int]] = []
    for p in sorted(root.glob("*.md")):
        st = p.stat()
        entries.append((p.name, st.st_mtime_ns, st.st_size))
    reg_path = root / "rules" / "elliott_rules.v1.json"
    if reg_path.is_file():
        st = reg_path.stat()
        entries.append(("rules/elliott_rules.v1.json", st.st_mtime_ns, st.st_size))
    return tuple(entries)


def get_cached_knowledge_index(root: Path = ROOT_DIR) -> list[dict[str, Any]]:
    root = Path(root).resolve()
    fp = _index_fingerprint(root)
    key = str(root)
    cached = _INDEX_CACHE.get(key)
    if cached is not None and cached[0] == fp:
        return cached[1]
    chunks = build_knowledge_index(root)
    _INDEX_CACHE[key] = (fp, chunks)
    return chunks


def save_knowledge_index(chunks: list[dict[str, Any]], path: Path) -> dict[str, Any]:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    raw_chunks = json.dumps(chunks, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    digest = hashlib.sha256(raw_chunks).hexdigest()
    payload = {"schema_version": "knowledge-index.v1", "chunk_count": len(chunks), "sha256": digest, "chunks": chunks}
    tmp = path.with_name(f".{path.name}.{os.getpid()}.tmp")
    tmp.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
    tmp.replace(path)
    return {"path": str(path), "chunk_count": len(chunks), "sha256": digest}


def load_knowledge_index(path: Path) -> list[dict[str, Any]]:
    payload = json.loads(Path(path).read_text(encoding="utf-8"))
    chunks = payload.get("chunks", [])
    raw_chunks = json.dumps(chunks, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    if hashlib.sha256(raw_chunks).hexdigest() != payload.get("sha256"):
        raise ValueError("knowledge index checksum mismatch")
    return chunks


def search_knowledge(
    chunks: list[dict[str, Any]],
    query: str,
    school: str | None = None,
    strict_school: bool = False,
    top_k: int = 5,
    bilingual_expand: bool = True,
    glossary: dict[str, tuple[str, ...]] | None = None,
) -> list[dict[str, Any]]:
    if school is not None and school not in ("CLASSICAL", "NEOWAVE"):
        raise ValueError("school must be CLASSICAL, NEOWAVE, or None")
    effective_query = expand_bilingual_query(query, glossary) if bilingual_expand else query
    q_tokens = _tokenize(effective_query)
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
    expected_school: str | None = None,
) -> dict[str, Any]:
    if expected_school is not None and expected_school not in ("CLASSICAL", "NEOWAVE"):
        raise ValueError("expected_school must be CLASSICAL, NEOWAVE, or None")
    root = root.resolve()
    reg = json.loads((root / "rules" / "elliott_rules.v1.json").read_text(encoding="utf-8"))
    rule_schools = {r["rule_id"]: r["school"] for r in reg.get("rules", [])}
    valid_md = {p.name for p in root.glob("*.md")} | {"rules/elliott_rules.v1.json", "rules/elliott_rules.schema.json"}

    missing_paths = [p for p in cited_paths if p not in valid_md and not (root / p).is_file()]
    missing_rules = [r for r in cited_rule_ids if r not in rule_schools]

    cross_school_rules: list[str] = []
    cross_school_paths: list[str] = []
    if expected_school is not None:
        for r in cited_rule_ids:
            if r in rule_schools and rule_schools[r] != expected_school:
                cross_school_rules.append(r)
        for p in cited_paths:
            if p in valid_md and p.endswith(".md"):
                p_school = classify_markdown_school(p)
                if p_school in ("CLASSICAL", "NEOWAVE") and p_school != expected_school:
                    cross_school_paths.append(p)

    failed = bool(missing_paths or missing_rules or cross_school_rules or cross_school_paths)
    return {
        "status": "FAIL" if failed else "PASS",
        "hallucinated_paths": missing_paths,
        "hallucinated_rule_ids": missing_rules,
        "cross_school_rule_ids": cross_school_rules,
        "cross_school_paths": cross_school_paths,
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
    ambiguities = []
    by_status: Counter[str] = Counter()
    for r in rules:
        rid = r["rule_id"]
        by_status[r["verification_status"]] += 1
        src_text = f"{r['source_profile']} {r['source_locator']}".lower()
        if "to_be_pinned" in src_text or "to pin" in src_text or "to be pinned" in src_text:
            unpinned_rules.append(rid)
        if rid not in combined_tools:
            unimplemented_rules.append(rid)
        exc_joined = " ".join(r.get("exceptions", [])).lower()
        if "inconsistency" in exc_joined or "unsettled" in exc_joined or "ambig" in exc_joined:
            ambiguities.append(rid)

    md_files = sorted(root.glob("*.md"))
    glossary = load_bilingual_glossary(root)
    return {
        "markdown_chapter_count": len(md_files),
        "total_registry_rules": len(rules),
        "verification_breakdown": dict(by_status),
        "unpinned_source_rules": unpinned_rules,
        "unimplemented_or_untagged_tool_rule_ids": unimplemented_rules,
        "known_source_ambiguity_rules": ambiguities,
        "bilingual_glossary_terms": len(glossary),
    }


def main() -> None:
    root = Path(sys.argv[1]) if len(sys.argv) > 1 else Path.cwd()
    chunks = build_knowledge_index(root)
    audit = audit_knowledge_consistency(root)
    print(json.dumps({"indexed_chunks": len(chunks), "audit": audit}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
