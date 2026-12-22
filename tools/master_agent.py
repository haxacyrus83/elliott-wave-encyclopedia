"""Evidence layer for the structural pipeline. One writer per store."""
import hashlib
import json
import re
from collections import Counter
from datetime import datetime, timezone
from functools import lru_cache

from jsonschema import Draft202012Validator

from tools.artifact_store import ArtifactStore
from tools.checkpoint_manager import CheckpointManager
from tools.elliott_structural_pipeline import run_structural_pipeline
from tools.knowledge_index import expand_bilingual_query
from tools.rule_engine import ROOT_DIR, evaluate_rule

VERSION = "1.0.0"


def digest(data):
    return hashlib.sha256(json.dumps(data, sort_keys=True, allow_nan=False,
                                     separators=(",", ":")).encode()).hexdigest()


@lru_cache(None)
def validator(kind):
    path = ROOT_DIR / "rules" / f"{kind}.v1.schema.json"
    return Draft202012Validator(json.loads(path.read_text(encoding="utf8")))


def compile_atoms(rows=None):
    if rows is None:
        path = ROOT_DIR / "rules/elliott_rules.v1.json"
        rows = json.loads(path.read_text(encoding="utf8"))["rules"]
    records = {}
    for row in rows:
        key = row["rule_id"]
        if key in records and records[key] != row:
            raise ValueError(f"CONFLICT: {key}")
        records[key] = row
    atoms = {}
    for key, row in sorted(records.items()):
        school, domain = row["school"], row["scope"]["pattern"]
        peers = sorted(k for k, r in records.items() if k != key and
                       (r["school"], r["scope"]["pattern"]) == (school, domain))
        if not row["source_locator"].strip():
            raise ValueError(f"missing locator: {key}")
        atom = dict(atom_id=key, atom_version=VERSION, title=key.replace("_", " "),
                    school=school, domain=domain, atom_type=row["rule_class"],
                    statement=row["predicate"], scope=row["scope"], preconditions=[],
                    consequences=[], exceptions=row["exceptions"], related_atom_ids=peers,
                    source_locators=[row["source_locator"]], confidence_basis="source",
                    implementation_refs=["tools/rule_engine.py:evaluate_rule"],
                    verification_status=row["verification_status"], source=row,
                    test_case_ids=[f"{key}/{t}" for t in sorted(row["tests"])])
        atom["content_sha256"] = digest(atom)
        validator("atom").validate(atom)
        atoms[key] = atom
    return atoms


def retrieve(atoms, school, query, domain=None, expand=False):
    terms = set(re.findall(r"\w+", expand_bilingual_query(query).lower().replace("_", " ")))
    hits = {}
    for key, a in atoms.items():
        if school != a["school"] or (domain and domain != a["domain"]):
            continue
        words = set(re.findall(r"\w+", (a["title"]+" "+a["statement"]).lower().replace("_", " ")))
        if key == query or (query not in atoms and terms & words):
            hits[key] = "id" if key == query else sorted(terms & words)
    if expand:
        for key in list(hits):
            for peer in atoms[key]["related_atom_ids"]:
                if peer in atoms and atoms[peer]["school"] == school and atoms[peer]["domain"] == atoms[key]["domain"]:
                    hits.setdefault(peer, "same pattern")
    return dict(evidence=[dict(atom=atoms[k], reason=v) for k, v in hits.items()],
                missing=[] if hits else [query])


class Memory:
    def __init__(self, root, backend=ArtifactStore):
        self.store = backend(root)
        self.jobs = CheckpointManager(root)

    def put(self, kind, payload):
        record = dict(version=VERSION, kind=kind, created=datetime.now(timezone.utc).isoformat(),
                      payload=payload)
        key = digest(record)
        record["content_sha256"] = key
        validator("memory").validate(record)
        self.store.save_artifact("memory", key, record)
        self.get(key, kind)
        return key

    def get(self, key, kind):
        if not re.fullmatch("[a-f0-9]{64}", key):
            raise ValueError("invalid reference")
        record = self.store.load_artifact("memory", key)
        validator("memory").validate(record)
        if record.pop("content_sha256") != key or digest(record) != key or record["kind"] != kind:
            raise ValueError("record mismatch")
        return record["payload"]

    def ingest(self, atoms):
        refs = {}
        for key, atom in atoms.items():
            validator("atom").validate(atom)
            if key != atom["atom_id"] or digest({k:v for k,v in atom.items() if k != "content_sha256"}) != atom["content_sha256"]:
                raise ValueError("atom mismatch")
            ref = refs[key] = atom["content_sha256"]
            try:
                if self.store.load_artifact("atoms", ref) != atom:
                    raise ValueError("atom collision")
            except FileNotFoundError:
                self.store.save_artifact("atoms", ref, atom)
        return refs

    def feedback(self, case, outcome, expected, reviewer):
        analysis = self.get(case, "case")
        if not reviewer.strip() or expected not in ("UNKNOWN", "REJECTED", "PROVISIONAL"):
            raise ValueError("review requires disposition and reviewer")
        return self.put("review", dict(case=case, outcome=outcome, reviewer=reviewer,
                                       expected=expected, observed=analysis["decision"],
                                       status="PENDING_REVIEW"))


def registry(atoms):
    return {f"{a['school']}/{a['domain']}": sorted(
        k for k,b in atoms.items() if (b["school"], b["domain"]) == (a["school"], a["domain"]))
        for a in atoms.values()}


def result(a, scope, status, evidence):
    key = a["atom_id"]
    worker = a["school"] + "/" + a["domain"]
    if a["verification_status"] == "DISPUTED":
        status = "CONFLICT"
    elif a["verification_status"] == "UNVERIFIED":
        status = "UNKNOWN"
    out = dict(specialist_id=worker, specialist_version=VERSION, scope=scope,
               school=a["school"], status=status, measurements={"engine": evidence},
               supporting_atom_ids=[key] if status == "PASS" else [],
               violated_atom_ids=[key] if status == "FAIL" else [],
               claims=[key] if status in ("PASS", "FAIL") else [],
               source_locators=a["source_locators"], assumptions=[],
               missing_inputs=[key] if status == "UNKNOWN" else [],
               uncertainty=[a["verification_status"]], handoff_requests=[],
               manifest={"atom":key, "sha256":a["content_sha256"]})
    validator("specialist").validate(out)
    return out


def verify_result(output, worker, key, scope, payload):
    """Recompute externally supplied claims, including evidence and citations."""
    validator("specialist").validate(output)
    if digest(output) != digest(dispatch(worker, key, scope, payload)):
        raise ValueError("unsupported specialist output")


def dispatch(worker, key, scope, payload):
    atoms = compile_atoms()
    if key not in registry(atoms).get(worker, []):
        raise ValueError("outside specialist scope")
    a = atoms[key]
    check = evaluate_rule(key, payload, a["school"])
    return result(a, scope, check["status"], check["evidence"])


def audit(scenario, atoms):
    checks, gaps, seen = [], [], {}
    school = scenario["school"]
    allowed = {"C_IMP": {"STANDARD_IMPULSE"}, "C_CORR": {"FLAT", "ZIGZAG"},
               "NW_CORR": {"EARLY_CORRECTIVE_PATTERN_DIAGNOSIS", "NEOWAVE_ZIGZAG",
                           "CORRECTIVE_FAMILY"}}.get(scenario["scenario_id"].rsplit("_", 1)[0], set())
    for raw in scenario.get("rules", []):
        key = raw.get("rule_id", "")
        a = atoms.get(key)
        if (not a or a["school"] != school or raw.get("school", school) != school
                or a["domain"] not in allowed or (a["domain"] in ("FLAT", "ZIGZAG")
                and not scenario["pattern"].startswith(a["domain"]))):
            gaps.append(key or "missing rule ID")
            continue
        status = raw.get("status", "UNKNOWN")
        if seen.setdefault(key, status) != status:
            status = "CONFLICT"
        checks.append(result(a, scenario["scenario_id"], status, raw.get("evidence")))
    objections = list(scenario.get("limitations", []))
    if not checks or gaps:
        objections.append("Incomplete registry coverage")
    if any(c["status"] != "PASS" for c in checks):
        objections.append("Unresolved or adverse check")
    return dict(scope=scenario["scenario_id"], school=school, checks=checks,
                missing=gaps, objections=objections, confirmed=False)


def synthesize(report, audits):
    groups = {}
    for scenario, item in zip(report["scenarios"], audits):
        # Compare alternatives only within a school and identical wave window.
        group = (scenario["school"], tuple(scenario["monowave_ids"]))
        checks = item["checks"]
        if any(c["status"] == "CONFLICT" for c in checks):
            tier = "CONFLICT"
        elif item["missing"] or not checks or any(c["status"] != "PASS" for c in checks):
            tier = "UNKNOWN"
        else:
            tier = "PROVISIONAL"
        groups.setdefault(group, {}).setdefault(tier, []).append(item["scope"])
    decision = "UNKNOWN"
    if any("PROVISIONAL" in g for g in groups.values()):
        decision = "PROVISIONAL"
    elif not groups and report["rejected_scenarios"]:
        decision = "REJECTED"
    return dict(decision=decision, comparison_groups=[
        dict(school=s, waves=list(w), tiers=t) for (s,w),t in groups.items()])


def analyze(data, memory, job="master", reviews=()):
    atoms = compile_atoms()
    refs = memory.ingest(atoms)
    fingerprint = digest([VERSION, data, refs, list(reviews)])
    checkpoint = memory.jobs.load(job)
    if checkpoint:
        state = checkpoint["state"]
        if state["fingerprint"] != fingerprint:
            raise ValueError("job input changed")
        if checkpoint["completed"]:
            saved = memory.get(state["case"], "case")
            if saved["fingerprint"] != fingerprint:
                raise ValueError("wrong case")
            return state["case"], saved
        pipeline = memory.get(state["pipeline"], "pipeline")
        if pipeline["fingerprint"] != fingerprint:
            raise ValueError("wrong pipeline")
        report = pipeline["report"]
    else:
        report = run_structural_pipeline(data)
        state = dict(fingerprint=fingerprint, pipeline=memory.put("pipeline", dict(
            fingerprint=fingerprint, report=report, data=data)), tasks=[])
        memory.jobs.save(job, "pipeline", state)
    candidates = report["scenarios"] + report["rejected_scenarios"]
    audits = []
    for i, scenario in enumerate(candidates):
        if i >= len(state["tasks"]):
            state["tasks"].append(memory.put("audit", audit(scenario, atoms)))
            memory.jobs.save(job, "audit", state)
        item = memory.get(state["tasks"][i], "audit")
        if item != audit(scenario, atoms):
            raise ValueError("inconsistent audit")
        audits.append(item)
    lessons = []
    for ref in reviews:
        review = memory.get(ref, "review")
        if memory.get(review["case"], "case")["input_hash"] == digest(data):
            lessons.append(ref)
    case = dict(fingerprint=fingerprint, input_hash=digest(data), atoms=refs,
                pipeline=state["pipeline"], audits=audits, review_alerts=lessons,
                primary=None, alternatives=[s["scenario_id"] for s in report["scenarios"]],
                rejected=[s["scenario_id"] for s in report["rejected_scenarios"]],
                status=report["status"], **synthesize(report, audits))
    state["case"] = memory.put("case", case)
    memory.jobs.save(job, "complete", state, completed=True)
    return state["case"], case


def evaluate_reviews(memory, refs):
    """Replay explicitly reviewed fixtures without changing canonical knowledge."""
    counts = Counter()
    regressions = []
    for ref in sorted(set(refs)):
        review = memory.get(ref, "review")
        case = memory.get(review["case"], "case")
        data = memory.get(case["pipeline"], "pipeline")["data"]
        replay = run_structural_pipeline(data)
        atoms = compile_atoms()
        checks = [audit(s, atoms) for s in replay["scenarios"]]
        actual = synthesize(replay, checks)["decision"]
        expected = review["expected"]
        counts["cases"] += 1
        counts["correct"] += int(actual == expected)
        counts["unknown"] += int(actual == "UNKNOWN")
        counts["false_acceptance"] += int(actual == "PROVISIONAL" and expected == "REJECTED")
        counts["false_rejection"] += int(actual == "REJECTED" and expected == "PROVISIONAL")
        if actual != expected:
            regressions.append(dict(review=ref, expected=expected, actual=actual))
    return dict(counts=dict(counts), regressions=regressions,
                accuracy=counts["correct"]/counts["cases"] if counts["cases"] else None,
                calibration=None, citation_precision=None)


if __name__ == "__main__":
    atoms = compile_atoms()
    print(json.dumps({k: Counter(a[k] for a in atoms.values()) for k in
                      ("school", "domain", "atom_type", "verification_status")}, indent=2))
