"""Prepare and audit a future Elliott Agent training run without training a model."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from tools.training_dataset_builder import export_dataset_bundle
from tools.knowledge_index import audit_knowledge_consistency
from tools.runtime_logging import reproducibility_manifest
from tools.artifact_store import write_json_atomic


def build_training_readiness_plan(root: str | Path, output_path: str | Path | None = None) -> dict[str, Any]:
    """Build a reproducible readiness plan; never downloads, trains, or fine-tunes a model."""
    repo = Path(root).resolve()
    dataset = export_dataset_bundle(repo)
    audit = audit_knowledge_consistency(repo)
    registry = json.loads((repo / "rules" / "elliott_rules.v1.json").read_text(encoding="utf-8"))
    statuses = [str(x.get("verification_status", "UNKNOWN")) for x in registry.get("rules", [])]
    all_rules_verified = bool(statuses) and all(s == "VERIFIED" for s in statuses)
    plan = {
        "schema_version": "elliott-training-readiness.v1",
        "mode": "PREPARATION_ONLY_NO_TRAINING",
        "training_started": False,
        "base_model_selected": None,
        "dataset": dataset,
        "knowledge_audit": audit,
        "registry": {
            "rule_count": len(statuses),
            "verification_breakdown": {s: statuses.count(s) for s in sorted(set(statuses))},
            "all_rules_verified": all_rules_verified,
        },
        "gates": {
            "dataset_exported": dataset.get("record_count", 0) > 0,
            "registry_scientifically_verified": all_rules_verified,
            "source_ambiguities_resolved": not audit.get("known_source_ambiguity_rules"),
            "training_allowed": False,
        },
        "manifest": reproducibility_manifest(repo, data_hash=dataset.get("jsonl_sha256")),
    }
    if output_path is not None:
        write_json_atomic(Path(output_path), plan)
    return plan


def main() -> int:
    parser = argparse.ArgumentParser(description="Prepare an Elliott Agent training readiness plan; no training is run.")
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--output", type=Path, default=Path("training_readiness_plan.json"))
    args = parser.parse_args()
    plan = build_training_readiness_plan(args.root, args.output)
    print(json.dumps(plan, ensure_ascii=False, indent=2))
    return 0 if plan["gates"]["dataset_exported"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
