"""Print a sanitized Feature Atlas; never enroll a host or execute a merge."""
import argparse
import json
import os
import subprocess
from pathlib import Path
from betterinstincts.feature_atlas import project, audit_inventory


def read(path):
    with Path(path).open("rb") as stream:
        data = stream.read(16 * 1024**2 + 1)
    if len(data) > 16 * 1024**2:
        raise ValueError("INPUT_BUDGET")
    return json.loads(data)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--registry", default="contracts/feature-atlas.v1.json")
    parser.add_argument("--input", help="Explicit sanitized host/provider observations")
    parser.add_argument("--verified-digests", help="Separate trusted adapter output; NEVER self-attest from input")
    parser.add_argument("--audit-repo", action="store_true", help="Audit tracked repository product paths, never game files")
    args = parser.parse_args(argv)
    try:
        data = read(args.input) if args.input else {"schema":"betterinstincts.feature-atlas.input/v1","hosts":[],"observations":[]}
        verified = frozenset(read(args.verified_digests)) if args.verified_digests else frozenset()
        registry = read(args.registry)
        result = project(registry, data, verified)
        if args.audit_repo:
            env = {k: v for k, v in os.environ.items()
                   if k not in {"GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE", "GIT_COMMON_DIR"}}
            paths = subprocess.check_output(["git","ls-files","-z"], cwd=Path(__file__).resolve().parents[1], env=env, text=True).split("\0")
            result["inventory_audit"] = audit_inventory(registry, paths)
        print(json.dumps(result, indent=2, sort_keys=True))
        return 0
    except (ValueError, TypeError, KeyError, AttributeError, OSError, subprocess.CalledProcessError):
        print(json.dumps({"status":"BLOCKED","reason":"INVALID_OR_UNREADABLE_ATLAS_INPUT"}))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
