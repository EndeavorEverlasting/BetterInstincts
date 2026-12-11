"""Explainable, read-only BIMM dependency and Sims-patch migration plans.

Only consumes the existing BIMM immutable release library and verified managed
state; never mutates Mods, saves, profile settings, or installs a candidate.
Declared publisher/build compatibility is never native game certification.
"""
from __future__ import annotations

from collections import defaultdict
from pathlib import Path

from betterinstincts.bimm import BIMM, BIMMError, MOD_ID, RELEASE_ID, _validate_id
from betterinstincts.compatibility import VERSION_RE

MAX_MODS = 100
MAX_CACHED_RELEASES = 2000
MAX_DEPENDENCIES = 2000
SCHEMA = "betterinstincts.bimm.planner/v1"


def _context(build, packs):
    if not isinstance(build, str) or not VERSION_RE.fullmatch(build):
        raise BIMMError("INVALID_TARGET_EXACT_GAME_BUILD")
    if not isinstance(packs, (list, tuple, set)) or len(packs) > 200:
        raise BIMMError("INVALID_TARGET_PACK_SET")
    checked = set()
    for pack in packs:
        if not isinstance(pack, str) or not 2 <= len(pack) <= 16 or not pack.replace("-", "").isalnum():
            raise BIMMError("INVALID_TARGET_PACK_ID")
        checked.add(pack.upper())
    return build, sorted(checked)


def _current(manager: BIMM):
    """Read current state with hash readback, without creating directories."""
    state = manager._state()
    installed = state["installed"]
    if len(installed) > MAX_MODS:
        raise BIMMError("PROFILE_MOD_BUDGET_EXCEEDED")
    result = {}
    for mod_id, row in installed.items():
        _validate_id(mod_id, MOD_ID, "INVALID_INSTALLED_MOD_ID")
        if not isinstance(row, dict) or not isinstance(row.get("version"), str):
            raise BIMMError("INVALID_INSTALLED_RELEASE")
        result[mod_id] = _validate_id(row["version"], RELEASE_ID, "INVALID_INSTALLED_VERSION")
    manager._verify_managed(result)
    return result


def _desired(base, selected):
    if selected is None:
        return dict(base)
    if not isinstance(selected, dict) or len(selected) > MAX_MODS:
        raise BIMMError("INVALID_PLANNED_COHORT")
    planned = dict(base)
    for mod_id, version in selected.items():
        _validate_id(mod_id, MOD_ID, "INVALID_PLANNED_MOD_ID")
        if version is None:
            planned.pop(mod_id, None)
        else:
            planned[mod_id] = _validate_id(version, RELEASE_ID, "INVALID_PLANNED_VERSION")
    if len(planned) > MAX_MODS:
        raise BIMMError("PROFILE_MOD_BUDGET_EXCEEDED")
    return planned


def _cycles(graph):
    """Canonical bounded simple-cycle detection with one report per SCC."""
    position = {}
    lowest = {}
    stack = []
    on_stack = set()
    groups = []
    next_index = 0

    def visit(node):
        nonlocal next_index
        position[node] = lowest[node] = next_index
        next_index += 1
        stack.append(node)
        on_stack.add(node)
        for dependent in sorted(graph.get(node, ())):
            if dependent not in position:
                visit(dependent)
                lowest[node] = min(lowest[node], lowest[dependent])
            elif dependent in on_stack:
                lowest[node] = min(lowest[node], position[dependent])
        if lowest[node] == position[node]:
            group = []
            while True:
                name = stack.pop()
                on_stack.remove(name)
                group.append(name)
                if name == node:
                    break
            if len(group) > 1 or node in graph.get(node, ()):
                groups.append(sorted(group))

    for node in sorted(graph):
        if node not in position:
            visit(node)
    return sorted(groups)


def dependency_graph(manager: BIMM, *, selections=None, game_build=None, packs=None):
    """What-if cohort, dependency edges, impact and exact patch declarations.

    Missing/wrong dependencies and disclaimed patches BLOCK; absent patch claims
    are REVIEW_REQUIRED. A clean graph is still just local manifest evidence.
    """
    before = _current(manager)
    chosen = _desired(before, selections)
    build, enabled_packs = _context(
        manager.build if game_build is None else game_build,
        manager.packs if packs is None else packs,
    )
    nodes = []
    edges = []
    by_mod = {}
    dependency_ids = defaultdict(set)
    blockers = []
    warnings = []

    for mod_id, version in sorted(chosen.items()):
        release = manager._release(mod_id, version)  # Verify cached byte hashes.
        builds = release.get("builds", [])
        requirements = release.get("requires", [])
        if len(requirements) > MAX_MODS:
            raise BIMMError("RELEASE_DEPENDENCY_BUDGET_EXCEEDED")
        patch = ("EXACT_DECLARED_MATCH_NOT_CERTIFIED" if build in builds
                 else "PATCH_NOT_DECLARED" if not builds
                 else "EXPLICIT_OTHER_BUILDS")
        missing_packs = sorted(set(release.get("packs", ())) - set(enabled_packs))
        by_mod[mod_id] = release
        nodes.append({"mod_id": mod_id, "version": version,
                      "patch_evidence": patch,
                      "missing_packs": missing_packs,
                      "hash_evidence": "LOCAL_RELEASE_BYTES_HASH_VERIFIED"})
        if patch == "EXPLICIT_OTHER_BUILDS":
            blockers.append({"code": "EXACT_PATCH_NOT_DECLARED_COMPATIBLE",
                             "mod_id": mod_id, "version": version})
        if patch == "PATCH_NOT_DECLARED":
            warnings.append({"code": "UNKNOWN_PATCH_CLAIM", "mod_id": mod_id})
        if missing_packs:
            blockers.append({"code": "PACKS_MISSING", "mod_id": mod_id,
                             "packs": missing_packs})
    for mod_id, release in sorted(by_mod.items()):
        for row in release.get("requires", []):
            if not isinstance(row, dict) or not isinstance(row.get("versions"), list):
                raise BIMMError("INVALID_CACHED_REQUIREMENT")
            required = _validate_id(row.get("mod_id"), MOD_ID, "INVALID_REQUIRED_MOD_ID")
            allowed = row["versions"]
            if not allowed or len(allowed) > 100:
                raise BIMMError("INVALID_REQUIRED_VERSIONS")
            for v in allowed:
                _validate_id(v, RELEASE_ID, "INVALID_REQUIRED_VERSION")
            actual = chosen.get(required)
            code = ("MISSING" if actual is None
                    else "SATISFIED" if actual in allowed else "WRONG_VERSION")
            edges.append({"from": mod_id, "to": required, "allowed_versions": sorted(set(allowed)),
                          "selected_version": actual, "status": code})
            if code != "SATISFIED":
                blockers.append({"code": "DEPENDENCY_" + code,
                                 "mod_id": mod_id, "requires": required})
            if actual is not None:
                dependency_ids[mod_id].add(required)
            if len(edges) > MAX_DEPENDENCIES:
                raise BIMMError("DEPENDENCY_GRAPH_BUDGET_EXCEEDED")
    cycles = _cycles({key: dependency_ids[key] for key in chosen})
    if cycles:
        warnings.append({"code": "DEPENDENCY_CYCLE_REVIEW", "groups": cycles})
    impact = {}
    inverse = defaultdict(set)
    for source, requirements in dependency_ids.items():
        for required in requirements:
            inverse[required].add(source)
    for mod_id in sorted(chosen):
        queue = sorted(inverse[mod_id])
        reachable = set()
        while queue:
            dependent = queue.pop(0)
            if dependent in reachable or dependent == mod_id:
                continue
            reachable.add(dependent)
            queue.extend(sorted(inverse[dependent] - reachable))
        impact[mod_id] = sorted(reachable)
    diff = []
    for mod_id in sorted(set(before) | set(chosen)):
        old, new = before.get(mod_id), chosen.get(mod_id)
        if old == new:
            kind = "UNCHANGED"
        elif old is None:
            kind = "ADD"
        elif new is None:
            kind = "REMOVE"
        else:
            kind = "SWITCH"
        if kind != "UNCHANGED":
            diff.append({"mod_id": mod_id, "action": kind, "from": old, "to": new})
    return {"schema": SCHEMA, "status": ("BLOCKED" if blockers else
            "REVIEW_REQUIRED" if warnings else "DECLARED_MATCH_NOT_GAME_CERTIFIED"),
            "game_build": build, "packs": enabled_packs, "before": before,
            "proposed": chosen, "nodes": nodes, "dependencies": edges,
            "reverse_dependents": impact, "cycles": cycles, "changes": diff,
            "blockers": blockers, "warnings": warnings,
            "mutation_authorized": False, "gameplay_certified": False,
            "proof_ceiling": "LOCAL_HASHES_AND_USER_SUPPLIED_BUILD_CLAIMS_ONLY"}


def patch_migration(manager: BIMM, *, target_build: str, target_packs=None):
    """Offer exact-claim cached options, never pick an ambiguous release or act."""
    build, packs = _context(
        target_build, manager.packs if target_packs is None else target_packs
    )
    before = _current(manager)
    releases = manager.list_releases()
    if len(releases) > MAX_CACHED_RELEASES:
        raise BIMMError("CACHED_RELEASE_BUDGET_EXCEEDED")
    by_mod = defaultdict(list)
    for item in releases:
        by_mod[item["mod_id"]].append(item)
    suggestions = {}
    actions = []
    unresolved = []
    for mod_id, current_version in sorted(before.items()):
        options = sorted((row["version"] for row in by_mod[mod_id]
                          if build in row["builds"]
                          and set(row.get("packs", ())).issubset(packs)))
        if current_version in options:
            status, candidate = "KEEP_DECLARED_MATCH", current_version
        elif len(options) == 1:
            status, candidate = "SINGLE_CACHED_CANDIDATE_REVIEW", options[0]
            suggestions[mod_id] = candidate
        elif options:
            status, candidate = "AMBIGUOUS_CACHED_CANDIDATES", None
            unresolved.append(mod_id)
        else:
            status, candidate = "NO_EXACT_PATCH_CANDIDATE", None
            unresolved.append(mod_id)
        actions.append({"mod_id": mod_id, "current_version": current_version,
                        "suggested_version": candidate,
                        "declared_match_options": options, "status": status,
                        "gameplay_certified": False})
    # Analyze all proposed changes together, including dependencies; preview only.
    graph = dependency_graph(manager, selections=suggestions,
                             game_build=build, packs=packs)
    needs_review = bool(suggestions or graph["warnings"] or graph["cycles"])
    result = "BLOCKED" if unresolved or graph["blockers"] else (
        "MANUAL_REVIEW_REQUIRED" if needs_review else "NO_CHANGE_DECLARED_MATCH_NOT_CERTIFIED")
    return {"schema": SCHEMA, "status": result, "from_game_build": manager.build,
            "target_game_build": build, "target_packs": packs,
            "installed_count": len(before), "candidate_switches": suggestions,
            "unresolved_mods": unresolved, "actions": actions, "cohort_graph": graph,
            "mutation_authorized": False, "automatic_switch_authorized": False,
            "gameplay_certified": False,
            "proof_ceiling": "USER_SUPPLIED_CACHED_RELEASE_CLAIMS_NO_HOST_GAME_PROOF"}
