"""Choose which household members a lifecycle acts on.

Shared by every household lifecycle: no selector means the whole household, and
an operator can narrow it with ``only`` or ``exclude``. A selector that matches
nothing, or matches ambiguously, raises. It never widens to everybody.

Pure selection over supplied members. It does not observe the game roster and
grants no permission to act.
"""
from __future__ import annotations

from typing import Mapping, Sequence

ATTRIBUTES = ("group", "life_stage", "employment")
_PREFIXES = ("key", "name", *ATTRIBUTES)


class HouseholdTargetingError(ValueError):
    """The requested subset is missing, unknown or ambiguous."""


def _norm(value: object) -> str:
    return " ".join(str(value).replace("_", " ").split()).casefold()


def _names(member: Mapping) -> set[str]:
    """Full names, aliases and the first word of each."""
    full = {_norm(n) for n in [member.get("name"), *(member.get("aliases") or [])] if n}
    return full | {n.split()[0] for n in full if n}


def _values(member: Mapping, attribute: str) -> set[str]:
    if attribute == "group":
        return {_norm(g) for g in member.get("groups") or []}
    value = member.get(attribute)
    return {_norm(value)} if value else set()


def _matches(members: Sequence[Mapping], field: str, wanted: str) -> list[str]:
    if field == "key":
        return [m["key"] for m in members if _norm(m["key"]) == wanted]
    if field == "name":
        return [m["key"] for m in members if wanted in _names(m)]
    return [m["key"] for m in members if wanted in _values(m, field)]


def _resolve(members: Sequence[Mapping], selector: object) -> list[str]:
    if not isinstance(selector, str) or not selector.strip():
        raise HouseholdTargetingError("EMPTY_TARGET_SELECTOR")
    prefix, sep, rest = selector.partition(":")
    field = prefix.strip().lower()
    if sep and field in _PREFIXES:
        fields, wanted = (field,), _norm(rest)
    else:
        fields, wanted = _PREFIXES, _norm(selector)
        if keys := _matches(members, "key", wanted):
            return keys
    hits = {f: found for f in fields if (found := _matches(members, f, wanted))}
    if not hits:
        raise HouseholdTargetingError(f"UNKNOWN_TARGET:{selector}")
    if len(hits.get("name", [])) > 1:
        raise HouseholdTargetingError(f"AMBIGUOUS_TARGET_NAME:{selector}")
    if len({tuple(found) for found in hits.values()}) > 1:
        raise HouseholdTargetingError(
            f"AMBIGUOUS_TARGET:{selector}:use one of " + ",".join(f"{f}:" for f in hits))
    return next(iter(hits.values()))


def select_targets(
    members: Sequence[Mapping],
    *,
    only: Sequence[str] | None = None,
    exclude: Sequence[str] | None = None,
) -> dict:
    """Return target and protected member keys, both in household order.

    A selector is a member key, a name or alias (full or first), or a value of
    ``group``, ``life_stage`` or ``employment``. Prefix it, as in
    ``group:grandparents``, when a bare word could mean two things.
    """
    if not isinstance(members, (list, tuple)) or not members:
        raise HouseholdTargetingError("HOUSEHOLD_MEMBERS_REQUIRED")
    keys = [m.get("key") if isinstance(m, Mapping) else None for m in members]
    if any(not isinstance(k, str) or not k.strip() for k in keys):
        raise HouseholdTargetingError("MEMBER_KEY_REQUIRED")
    if len({_norm(k) for k in keys}) != len(keys):
        raise HouseholdTargetingError("MEMBER_KEYS_MUST_BE_UNIQUE")
    for label, value in (("ONLY", only), ("EXCEPT", exclude)):
        if value is not None and (isinstance(value, str) or not value):
            raise HouseholdTargetingError(f"{label}_MUST_NAME_AT_LEAST_ONE_TARGET")
    chosen = set(keys) if only is None else {k for s in only for k in _resolve(members, s)}
    chosen -= {k for s in exclude or [] for k in _resolve(members, s)}
    if not chosen:
        raise HouseholdTargetingError("NO_TARGETS_LEFT")
    return {
        "scope": "WHOLE_HOUSEHOLD" if len(chosen) == len(keys) else "SUBSET",
        "targets": [k for k in keys if k in chosen],
        "protected": [k for k in keys if k not in chosen],
    }
