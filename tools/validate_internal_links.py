#!/usr/bin/env python3
"""Validate local Markdown links without fetching external URLs."""
from __future__ import annotations
import re
import sys
from pathlib import Path
from urllib.parse import unquote

LINK_RE = re.compile(r"!?\\]\\(\\s*(?:<([^>]+)>|([^\\s)]+))")

def local_target(source: Path, raw: str, root: Path) -> Path | None:
    target=raw.strip()
    if not target or target.startswith("#"):
        return None
    lowered=target.lower()
    if lowered.startswith(("http://","https://","mailto:","tel:","data:","ftp://")):
        return None
    target=target.split("#",1)[0].split("?",1)[0]
    if not target:
        return None
    decoded=unquote(target)
    candidate=(source.parent/decoded).resolve()
    try:
        candidate.relative_to(root.resolve())
    except ValueError:
        return candidate
    return candidate

def validate_tree(root: Path) -> list[str]:
    root=root.resolve()
    errors=[]
    for source in sorted(root.rglob("*.md")):
        if ".git" in source.parts:
            continue
        try:
            lines=source.read_text(encoding="utf-8").splitlines()
        except (OSError,UnicodeError) as exc:
            errors.append(f"{source.relative_to(root)}: cannot read: {exc}")
            continue
        for line_no,line in enumerate(lines,1):
            for match in LINK_RE.finditer(line):
                raw=match.group(1) or match.group(2) or ""
                target=local_target(source,raw,root)
                if target is None:
                    continue
                try:
                    target.relative_to(root)
                except ValueError:
                    errors.append(f"{source.relative_to(root)}:{line_no}: link escapes repository: {raw}")
                    continue
                if not target.exists():
                    errors.append(f"{source.relative_to(root)}:{line_no}: missing local target: {raw}")
    return errors

def main() -> int:
    root=Path(sys.argv[1]) if len(sys.argv)>1 else Path.cwd()
    errors=validate_tree(root)
    if errors:
        print("\n".join(errors))
        print(f"FAILED: {len(errors)} broken internal Markdown link(s)")
        return 1
    print("PASS: all local Markdown links resolve")
    return 0

if __name__=="__main__":
    raise SystemExit(main())
