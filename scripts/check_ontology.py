"""Fail-closed, repository-only ontology consultation checks.

This does not authorize game execution or certify gameplay. Git history confirms
a consultation record predates source mutation *within the candidate branch*;
it cannot attest that a human actually read the record.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ONTOLOGY = Path("contracts/ontology.v1.json")
CONSULTATIONS = Path("contracts/consultations")
REQUIRED = (
    "proposed_capability", "affected_concepts", "relevant_canonical_owners",
    "invariants_checked", "game_build_scope", "evidence_ceiling",
    "player_save_control_impact", "expected_outcome", "negative_tests",
    "rollback_path", "unresolved_unknowns", "files_expected", "decision",
)
DECISIONS = {
    "ADMIT_FOR_OFFLINE_PROTOTYPE", "REQUIRE_ONTOLOGY_AMENDMENT",
    "BLOCK_UNSAFE", "DEFER_FOR_GAME_EVIDENCE",
}


def read_json(path: Path) -> dict:
    item = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(item, dict):
        raise ValueError(f"{path}: root must be an object")
    return item


def validate_ontology(data: dict, root: Path = ROOT) -> None:
    if data.get("schema") != "betterinstincts.ontology/v1":
        raise ValueError("ONTOLOGY_SCHEMA_INVALID")
    concepts = data.get("concepts")
    if not isinstance(concepts, dict) or not concepts:
        raise ValueError("ONTOLOGY_CONCEPTS_MISSING")
    for name, concept in concepts.items():
        if not isinstance(concept, dict) or not name or not concept.get("definition"):
            raise ValueError(f"CONCEPT_INVALID:{name}")
        owner = concept.get("canonical_owner")
        if not isinstance(owner, str) or not (root / owner).is_file():
            raise ValueError(f"CONCEPT_OWNER_MISSING:{name}")
    if int(data.get("revision", 0)) >= 2:
        identity = data.get("product_identity") or {}
        if not isinstance(identity, dict) or "OPEN" not in identity.get("capability_ceiling", ""):
            raise ValueError("ONTOLOGY_OPEN_CAPABILITY_FREEDOM_MISSING")
        required_semantics = {
            "SITUATION", "DOMAIN_CAPABILITY", "GOAL_THREAD", "ACTIVITY",
            "RESOURCE_CLAIM", "TIME_WINDOW", "CONTINGENCY", "INTERRUPTION",
            "RESUME_CONDITION", "MECHANIC_PATH", "COORDINATION_CYCLE",
        }
        if not required_semantics.issubset(concepts):
            raise ValueError("ONTOLOGY_SEMANTIC_CONCEPTS_MISSING")
        required_invariants = {"BI-ONT-013", "BI-ONT-014", "BI-ONT-015",
                               "BI-ONT-016", "BI-ONT-017", "BI-ONT-018"}
        if not required_invariants.issubset({x.get("id") for x in data.get("invariants", [])}):
            raise ValueError("ONTOLOGY_SEMANTIC_INVARIANTS_MISSING")
    relations = data.get("relations", [])
    if not isinstance(relations, list) or not relations:
        raise ValueError("ONTOLOGY_RELATIONS_MISSING")
    for edge in relations:
        if any(edge.get(k) not in concepts for k in ("from", "to")) or not edge.get("predicate"):
            raise ValueError("ONTOLOGY_RELATION_INVALID")
    invariants = data.get("invariants", [])
    ids = [x.get("id") for x in invariants]
    if not ids or any(not isinstance(x, str) for x in ids) or len(ids) != len(set(ids)):
        raise ValueError("ONTOLOGY_INVARIANTS_INVALID")
    for entry in invariants:
        if not entry.get("rule") or not entry.get("owned_by"):
            raise ValueError("ONTOLOGY_INVARIANT_EMPTY")
        for owner in entry["owned_by"]:
            if not (root / owner).is_file():
                raise ValueError(f"INVARIANT_OWNER_MISSING:{owner}")


def is_behavior_mutation(path: str) -> bool:
    if path == "AGENTS.md":
        return True
    if path.startswith((".github/workflows/", ".cursor/rules/", "betterinstincts/", "scripts/", "tests/", "compatibility/")):
        return True
    if path.startswith("contracts/") and path.endswith(".json"):
        return not (path == ONTOLOGY.as_posix() or path.startswith(CONSULTATIONS.as_posix() + "/"))
    return False


def ontology_for_consultation(data: dict, current: dict, root: Path = ROOT) -> dict:
    """Resolve a receipt's original Git blob, not today's edited ontology.

    A later ontology revision must never retroactively rewrite what an agent
    consulted. The historical version is used for the recorded concept IDs.
    """
    sha = data.get("ontology_blob_sha")
    if not isinstance(sha, str) or len(sha) != 40 or any(c not in "0123456789abcdef" for c in sha):
        raise ValueError("CONSULTATION_ONTOLOGY_VERSION_MISMATCH")
    raw = (root / ONTOLOGY).read_bytes()
    current_sha = hashlib.sha1(b"blob " + str(len(raw)).encode("ascii") + bytes([0]) + raw).hexdigest()
    if sha == current_sha:
        return current
    result = subprocess.run(
        ["git", "cat-file", "blob", sha], cwd=root,
        capture_output=True, check=False,
    )
    if result.returncode:
        raise ValueError("CONSULTATION_ONTOLOGY_VERSION_MISMATCH")
    blob = result.stdout
    if hashlib.sha1(b"blob " + str(len(blob)).encode("ascii") + bytes([0]) + blob).hexdigest() != sha:
        raise ValueError("CONSULTATION_ONTOLOGY_VERSION_MISMATCH")
    try:
        prior = json.loads(blob.decode("utf-8"))
        validate_ontology(prior, root)
        return prior
    except (UnicodeDecodeError, ValueError, json.JSONDecodeError) as exc:
        raise ValueError("CONSULTATION_ONTOLOGY_VERSION_MISMATCH") from exc


def validate_consultation(data: dict, ontology: dict, changed: list[str], root: Path = ROOT) -> None:
    if data.get("schema") != "betterinstincts.ontology-consultation/v1":
        raise ValueError("CONSULTATION_SCHEMA_INVALID")
    for field in REQUIRED:
        value = data.get(field)
        if value is None or value == "" or value == []:
            raise ValueError(f"CONSULTATION_FIELD_MISSING:{field}")
    if data.get("ontology") != ONTOLOGY.as_posix():
        raise ValueError("CONSULTATION_WRONG_ONTOLOGY")
    reference = ontology_for_consultation(data, ontology, root)
    if data.get("game_build_scope") != "REPOSITORY_OFFLINE_ONLY" and not data.get("game_build_scope", "").startswith("EXACT_GAME_BUILD:"):
        raise ValueError("CONSULTATION_GAME_BUILD_AMBIGUOUS")
    if data.get("evidence_ceiling") == "GAME_CERTIFIED" and data.get("game_build_scope") == "REPOSITORY_OFFLINE_ONLY":
        raise ValueError("CONSULTATION_OFFLINE_PROOF_INFLATED")
    concepts = set(reference["concepts"])
    invs = {x["id"] for x in reference["invariants"]}
    if set(data["affected_concepts"]) - concepts:
        raise ValueError("CONSULTATION_UNKNOWN_CONCEPT")
    if set(data["invariants_checked"]) - invs:
        raise ValueError("CONSULTATION_UNKNOWN_INVARIANT")
    universal = {"BI-ONT-001", "BI-ONT-002", "BI-ONT-003", "BI-ONT-005", "BI-ONT-006", "BI-ONT-008", "BI-ONT-010", "BI-ONT-012"}
    if not universal.issubset(set(data["invariants_checked"])):
        raise ValueError("CONSULTATION_UNIVERSAL_INVARIANTS_MISSING")
    if data["decision"] not in DECISIONS:
        raise ValueError("CONSULTATION_DECISION_INVALID")
    for owner in data["relevant_canonical_owners"]:
        if not isinstance(owner, str) or not (root / owner).is_file():
            raise ValueError(f"CONSULTATION_UNKNOWN_OWNER:{owner}")
    missing = set(changed) - set(data["files_expected"])
    if missing:
        raise ValueError("CONSULTATION_UNMAPPED_MUTATIONS:" + ",".join(sorted(missing)))
    if data["decision"] != "ADMIT_FOR_OFFLINE_PROTOTYPE" and changed:
        raise ValueError("CONSULTATION_NOT_ADMITTED")


def git(*args: str, root: Path = ROOT) -> str:
    run = subprocess.run(
        ["git", *args], cwd=root, capture_output=True, text=True, check=False,
    )
    if run.returncode:
        raise ValueError("GIT_CHECK_FAILED:" + " ".join(args) + ":" + run.stderr.strip())
    return run.stdout.strip()


def changed_in_branch(base: str, root: Path = ROOT) -> list[str]:
    return [p for p in git("diff", "--name-only", f"{base}...HEAD", root=root).splitlines()
            if is_behavior_mutation(p)]


def first_mutation_commit(base: str, root: Path = ROOT) -> str | None:
    for commit in git("rev-list", "--reverse", f"{base}..HEAD", root=root).splitlines():
        changed = git("diff-tree", "--no-commit-id", "--name-only", "-r", commit, root=root).splitlines()
        if any(is_behavior_mutation(p) for p in changed):
            return commit
    return None


def manifest_precedes(path: str, first_change: str, root: Path = ROOT) -> bool:
    # Git only: a record introduced in the *same* commit as source code is too late.
    proc = subprocess.run(
        ["git", "cat-file", "-e", f"{first_change}^:{path}"],
        cwd=root, capture_output=True, check=False,
    )
    return proc.returncode == 0


def check_branch(base: str, root: Path = ROOT) -> tuple[int, int]:
    """Check EVERY behavior mutation commit against consultation in its parent.

    A receipt added later cannot legitimize earlier changes. Separate sprints
    can consult different historical ontology revisions without rewriting them.
    """
    ontology = read_json(root / ONTOLOGY)
    validate_ontology(ontology, root)
    mutated = changed_in_branch(base, root)
    used: set[str] = set()
    for commit in git("rev-list", "--reverse", f"{base}..HEAD", root=root).splitlines():
        paths = [
            p for p in git("diff-tree", "--no-commit-id", "--name-only", "-r", commit, root=root).splitlines()
            if is_behavior_mutation(p)
        ]
        if not paths:
            continue
        parent = commit + "^"
        manifests = [
            p for p in git("ls-tree", "-r", "--name-only", parent, "--", CONSULTATIONS.as_posix(), root=root).splitlines()
            if p.endswith(".json")
        ]
        for path in paths:
            matching = None
            for manifest in manifests:
                try:
                    recorded = json.loads(git("show", f"{parent}:{manifest}", root=root))
                    validate_consultation(recorded, ontology, [path], root)
                    matching = manifest
                    break
                except (ValueError, KeyError, TypeError, json.JSONDecodeError):
                    continue
            if matching is None:
                raise ValueError(f"ONTOLOGY_CONSULTATION_REQUIRED_BEFORE_PROTOTYPE:{commit}:{path}")
            used.add(matching)
    require_active_branch_consultation(base, ontology, mutated, root)
    return (len(mutated), len(used))



REVISION_12_FLOOR_BLOB = "7956c3c69b2c520cd0fdbca1ba3f34fe693738b6"


def active_ontology_blob(root: Path = ROOT) -> str:
    raw = (root / ONTOLOGY).read_bytes()
    return hashlib.sha1(b"blob " + str(len(raw)).encode("ascii") + bytes([0]) + raw).hexdigest()


def require_current_consultation(record: dict, root: Path = ROOT) -> None:
    if record.get("ontology_blob_sha") != active_ontology_blob(root):
        raise ValueError("STALE_ONTOLOGY_CONSULTATION_RECONSULT_CURRENT")


def validate_revision_guard(data: dict, root: Path = ROOT) -> None:
    """Current semantic floor, not an assertion of runtime authority."""
    revision = data.get("revision", 0)
    if not isinstance(revision, int) or revision < 13:
        raise ValueError("ACTIVE_ONTOLOGY_REVISION_STALE")
    prior = ontology_for_consultation({"ontology_blob_sha": REVISION_12_FLOOR_BLOB}, data, root)
    validate_cumulative_floor(prior, data)
    required = {"BI-ONT-%03d" % i for i in range(55, 63)}
    if not required.issubset({item["id"] for item in data["invariants"]}):
        raise ValueError("ONTOLOGY_SOVEREIGNTY_INVARIANTS_MISSING")
    for path, marker in (("docs/ONTOLOGY.md", f"# BetterInstincts ontology — v1, revision {revision} "), ("AGENTS.md", f"Ontology revision {revision}:")):
        if marker not in (root / path).read_text(encoding="utf-8"):
            raise ValueError("ONTOLOGY_REVISION_POINTER_DRIFT:" + path)
    glossary = read_json(root / "contracts/glossary.v1.json")["terms"]
    for key in ("privacy", "engineering"):
        for term in data["namespaces"][key].split(","):
            if glossary.get(term, {}).get("definition") != data["concepts"][term]["definition"]:
                raise ValueError("ONTOLOGY_GLOSSARY_DRIFT:" + term)



def validate_cumulative_floor(previous: dict, current: dict) -> None:
    for key, item in previous["concepts"].items():
        if current["concepts"].get(key) != item:
            raise ValueError("ONTOLOGY_CUMULATIVE_CONCEPT_LOST:" + key)
    for edge in previous["relations"]:
        if edge not in current["relations"]:
            raise ValueError("ONTOLOGY_CUMULATIVE_RELATION_LOST")
    for item in previous["invariants"]:
        if item not in current["invariants"]:
            raise ValueError("ONTOLOGY_CUMULATIVE_INVARIANT_LOST:" + item["id"])


def require_active_branch_consultation(base: str, ontology: dict, mutated: list[str], root: Path = ROOT) -> None:
    """Reconcile a candidate with current main without reinterpreting old receipts."""
    previous = json.loads(git("show", f"{base}:{ONTOLOGY.as_posix()}", root=root))
    if previous.get("revision", 0) < 13:
        return  # pre-migration history remains admissible under the historical gate
    if ontology["revision"] < previous["revision"]:
        raise ValueError("ACTIVE_BRANCH_ONTOLOGY_STALE")
    validate_cumulative_floor(previous, ontology)
    if ontology["revision"] == previous["revision"] and previous != ontology:
        raise ValueError("ONTOLOGY_CHANGED_WITHOUT_REVISION")
    paths = git("diff", "--name-only", f"{base}...HEAD", "--", CONSULTATIONS.as_posix(), root=root).splitlines()
    covered = set()
    for path in paths:
        if not path.endswith(".json") or not (root / path).is_file():
            continue
        try:
            record = read_json(root / path)
            require_current_consultation(record, root)
            admitted = sorted(set(mutated).intersection(record["files_expected"]))
            if admitted:
                validate_consultation(record, ontology, admitted, root)
                covered.update(admitted)
        except (OSError, ValueError, KeyError, TypeError):
            continue
    missing = set(mutated) - covered
    if missing:
        raise ValueError("ACTIVE_BRANCH_RECONSULTATION_REQUIRED:" + ",".join(sorted(missing)))



def validate_active_workflow_consultation_refs(root: Path = ROOT) -> None:
    """Reject stale literal operational receipts without rewriting historical audits."""
    for path in sorted((root / ".github/workflows").glob("*.y*ml")):
        for line in path.read_text(encoding="utf-8").splitlines():
            if line.lstrip().startswith("#") or "scripts.semantic_preflight" not in line:
                continue
            match = re.search(r"--consultation\s+['\"]?(contracts/consultations/[^\s'\"]+\.json)", line)
            if match is None:
                raise ValueError("WORKFLOW_PREFLIGHT_RECEIPT_NOT_STATICALLY_RESOLVED:" + path.name)
            require_current_consultation(read_json(root / match.group(1)), root)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-ref", default=None, help="PR base commit to audit temporal consultation order")
    parser.add_argument("--consultation", default=None, help="Validate one pre-prototype consultation JSON")
    args = parser.parse_args()
    try:
        data = read_json(ROOT / ONTOLOGY)
        validate_ontology(data)
        validate_revision_guard(data)
        validate_active_workflow_consultation_refs()
        if args.consultation:
            validate_consultation(read_json(ROOT / args.consultation), data, [])
        if args.base_ref:
            changed, manifests = check_branch(args.base_ref)
            print(f"ONTOLOGY_GATE_PASS changed={changed} early_consultations={manifests}")
        else:
            print("ONTOLOGY_SCHEMA_PASS (branch chronology not checked)")
    except (OSError, ValueError, KeyError, TypeError, json.JSONDecodeError) as exc:
        print(f"ONTOLOGY_GATE_FAIL {exc}")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
