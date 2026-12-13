"""Cross-platform lot coordinate evidence reducer (not a Sims .blueprint parser).

The EA layout must be obtained by a separately validated decoder and supplied
as typed coordinates bound to an inspected bundle SHA-256. An untrusted sidecar
is allowed for analysis but cannot independently certify EA geometry.
"""
from __future__ import annotations

import hashlib
import json
import re
from typing import Mapping

SHA = re.compile(r"^[0-9a-f]{64}$")
ID = re.compile(r"^[A-Z][A-Z0-9_-]{1,63}$")


class LotGeometryError(ValueError):
    pass


def inspect_coordinates(observation: Mapping, *, source_sha256: str,
                        trusted_evidence_hashes: frozenset[str] = frozenset()) -> dict:
    if not isinstance(observation, Mapping) or observation.get("schema") != "betterinstincts.lot-geometry-observation/v1":
        raise LotGeometryError("GEOMETRY_SCHEMA_INVALID")
    if not isinstance(source_sha256, str) or not SHA.fullmatch(source_sha256):
        raise LotGeometryError("SOURCE_SHA256_INVALID")
    if observation.get("source_sha256") != source_sha256:
        raise LotGeometryError("GEOMETRY_SOURCE_DIGEST_MISMATCH")
    if observation.get("coordinate_frame") != "LOT_TILE":
        raise LotGeometryError("UNSUPPORTED_COORDINATE_FRAME")
    decoder = observation.get("decoder_id")
    if not isinstance(decoder, str) or not re.fullmatch(r"[a-z][a-z0-9_-]{2,60}", decoder):
        raise LotGeometryError("DECODER_ID_INVALID")
    width, depth = observation.get("width"), observation.get("depth")
    if type(width) is not int or type(depth) is not int or not (4 <= width <= 128 and 4 <= depth <= 128):
        raise LotGeometryError("LOT_BOUNDS_INVALID")
    features = observation.get("features")
    if not isinstance(features, list) or not (2 <= len(features) <= 64):
        raise LotGeometryError("LOT_GEOMETRY_FEATURE_COUNT_INVALID")
    seen = set()
    pools, walls = [], []
    for feature in features:
        if not isinstance(feature, Mapping):
            raise LotGeometryError("GEOMETRY_FEATURE_MALFORMED")
        name, kind = feature.get("id"), feature.get("kind")
        x, y = feature.get("x"), feature.get("y")
        if not isinstance(name, str) or not ID.fullmatch(name) or name in seen:
            raise LotGeometryError("GEOMETRY_FEATURE_ID_INVALID")
        seen.add(name)
        if kind not in {"POOL", "WALL", "ROOM_BOUNDARY", "STAIR_LANDING"}:
            raise LotGeometryError("GEOMETRY_FEATURE_KIND_INVALID")
        if type(x) is not int or type(y) is not int or not (0 <= x < width and 0 <= y < depth):
            raise LotGeometryError("GEOMETRY_FEATURE_OUTSIDE_LOT")
        story = feature.get("story")
        if story not in {"BASEMENT_1", "BASEMENT_2", "FLOOR_1", "FLOOR_2", "UNKNOWN_STORY"}:
            raise LotGeometryError("GEOMETRY_STORY_INVALID")
        if kind == "POOL":
            pools.append((x, y, name))
        if kind == "WALL":
            walls.append((x, y, name))
    if len(pools) != 1 or len(walls) != 1:
        raise LotGeometryError("SINGLE_POOL_AND_TARGET_WALL_REQUIRED")
    pool, wall = pools[0], walls[0]
    dx, dy = abs(pool[0] - wall[0]), abs(pool[1] - wall[1])
    opposite_x = ((pool[0] < width / 4 and wall[0] >= 3 * width / 4) or
                  (wall[0] < width / 4 and pool[0] >= 3 * width / 4))
    opposite_y = ((pool[1] < depth / 4 and wall[1] >= 3 * depth / 4) or
                  (wall[1] < depth / 4 and pool[1] >= 3 * depth / 4))
    if opposite_x or opposite_y:
        relation = "OPPOSITE_REGIONS"
    elif max(dx, dy) <= 2:
        relation = "NEAR_GRID_COORDINATES_NOT_ENGINE_ADJACENCY"
    else:
        relation = "SEPARATED_NOT_OPPOSITE_QUARTILES"
    raw = json.dumps(observation, sort_keys=True, separators=(",", ":")).encode("utf-8")
    evidence_digest = hashlib.sha256(raw).hexdigest()
    trusted = evidence_digest in trusted_evidence_hashes
    return {
        "schema": "betterinstincts.lot-geometry-result/v1",
        "source_sha256": source_sha256,
        "evidence_sha256": evidence_digest,
        "decoder_id": decoder,
        "pool_feature_id": pool[2], "wall_feature_id": wall[2],
        "separation_grid_tiles": {"x": dx, "y": dy},
        "relation": relation,
        "geometry_proof": ("TRUSTED_PROVIDER_EVIDENCE_REF_NOT_GAMEPLAY_CERT"
                           if trusted else "UNVERIFIED_DECLARED_COORDINATES"),
        "ea_native_parser_proved_by_this_module": False,
        "lot_config_root_cause": "UNKNOWN",
        "game_input_authorized": False,
        "proof_ceiling": "TYPED_COORDINATE_REDUCTION_NOT_NATIVE_FLOORPLAN_OR_SIM_TRAVERSAL",
    }
