"""Opt-in read-only bridge to pinned native Sims blueprint architecture decoder.

Reuses original ZIP intake. Decoder is never invoked by default inspect,
and its data does not certify Sims gameplay or EA-engine root cause.
"""
from __future__ import annotations
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import zipfile
from betterinstincts.lot_artifact_intake import inspect, MAX_MEMBER

REPO = Path(__file__).resolve().parents[1]
PROJECT = REPO / "native_lot_decoder" / "BetterInstincts.LotDecoder.csproj"
MAX_REPORT = 2_500_000
MAX_BLUEPRINT = 64 * 1024 * 1024


class NativeLotBridgeError(ValueError):
    pass


def _blueprint(source: Path) -> tuple[bytes, str, str]:
    """Read one explicit original .blueprint or one validated ZIP member."""
    if source.is_symlink() or not source.is_file():
        raise NativeLotBridgeError("NATIVE_INPUT_NOT_REGULAR")
    if source.suffix.lower() not in {".blueprint", ".zip"}:
        raise NativeLotBridgeError("NATIVE_EXPLICIT_BLUEPRINT_OR_ZIP_REQUIRED")
    report = inspect(source)
    if source.suffix.lower() == ".blueprint":
        if source.stat().st_size > MAX_BLUEPRINT:
            raise NativeLotBridgeError("NATIVE_BLUEPRINT_SIZE_REJECTED")
        content = source.read_bytes()
        digest = hashlib.sha256(content).hexdigest()
        if digest != report["source_sha256"]:
            raise NativeLotBridgeError("NATIVE_SOURCE_CHANGED")
        return content, digest, digest
    if report["bundle_status"] != "CANDIDATE_COMPLETE_LOT_BUNDLE":
        raise NativeLotBridgeError("NATIVE_BUNDLE_NOT_SINGLE_LOT_CANDIDATE")
    blueprint_rows = [row for row in report["components"] if row["kind"] == "LOT_BLUEPRINT"]
    if len(blueprint_rows) != 1:
        raise NativeLotBridgeError("NATIVE_BLUEPRINT_AMBIGUOUS")
    row = blueprint_rows[0]
    if row["bytes"] > MAX_MEMBER:
        raise NativeLotBridgeError("NATIVE_BLUEPRINT_TOO_LARGE")
    try:
        with zipfile.ZipFile(source, "r") as bundle:
            with bundle.open(row["name"], "r") as reader:
                content = reader.read(MAX_BLUEPRINT + 1)
    except (OSError, RuntimeError, zipfile.BadZipFile) as exc:
        raise NativeLotBridgeError("NATIVE_BLUEPRINT_ZIP_READ_FAILED") from exc
    digest = hashlib.sha256(content).hexdigest()
    if len(content) != row["bytes"] or digest != row["sha256"]:
        raise NativeLotBridgeError("NATIVE_BLUEPRINT_HASH_MISMATCH")
    return content, digest, report["source_sha256"]


def decode_explicit(source: str | Path, *, runtime: str = "dotnet",
                    runner=None) -> dict:
    """Fixed argv, no shell, no automatic NuGet restore; mockable runner."""
    path = Path(source).expanduser()
    content, component_sha, bundle_sha = _blueprint(path)
    if runtime != "dotnet":
        raise NativeLotBridgeError("NATIVE_RUNTIME_UNSUPPORTED")
    if runner is None and shutil.which("dotnet") is None:
        raise NativeLotBridgeError("DOTNET_SDK_NOT_AVAILABLE")
    argv = ["dotnet", "run", "--no-restore", "--no-launch-profile",
            "--project", str(PROJECT), "--", "-"]
    if runner is None:
        runner = subprocess.run
    flags = subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0
    try:
        result = runner(argv, input=content, stdout=subprocess.PIPE,
                        stderr=subprocess.DEVNULL, check=False, timeout=35,
                        creationflags=flags)
    except (subprocess.TimeoutExpired, FileNotFoundError, OSError) as exc:
        raise NativeLotBridgeError("NATIVE_DECODER_EXECUTION_FAILED") from None
    if result.returncode != 0 or not isinstance(result.stdout, bytes) or len(result.stdout) > MAX_REPORT:
        raise NativeLotBridgeError("NATIVE_DECODER_FAILED_OR_OUTPUT_LIMIT")
    try:
        decoded = json.loads(result.stdout)
    except (json.JSONDecodeError, UnicodeError) as exc:
        raise NativeLotBridgeError("NATIVE_DECODER_JSON_INVALID") from exc
    if (not isinstance(decoded, dict)
            or decoded.get("schema") != "betterinstincts.native-lot-architecture/v1"
            or decoded.get("source_sha256") != component_sha
            or decoded.get("parser") != "LlamaLogic.Architecture/1.0.0"
            or decoded.get("mutates_game") is not False
            or decoded.get("gameplay_certified") is not False):
        raise NativeLotBridgeError("NATIVE_DECODER_PROVENANCE_INVALID")
    blocks = decoded.get("blocks")
    size = decoded.get("lot_size")
    if (not isinstance(blocks, list) or len(blocks) > 10_000
            or not isinstance(size, dict) or type(size.get("x")) is not int
            or type(size.get("z")) is not int or not 4 <= size["x"] <= 128
            or not 4 <= size["z"] <= 128):
        raise NativeLotBridgeError("NATIVE_DECODER_BOUNDS_INVALID")
    seen = set()
    pool_count = 0
    for block in blocks:
        if not isinstance(block, dict):
            raise NativeLotBridgeError("NATIVE_BLOCK_MALFORMED")
        block_id = block.get("id")
        if type(block_id) is not int or not 0 <= block_id <= 65535 or block_id in seen:
            raise NativeLotBridgeError("NATIVE_BLOCK_ID_INVALID")
        seen.add(block_id)
        kind = block.get("kind")
        if kind not in {"POOL", "STANDARD", "FENCE", "FOUNTAIN"}:
            raise NativeLotBridgeError("NATIVE_BLOCK_KIND_INVALID")
        pool_count += kind == "POOL"
        if type(block.get("level")) is not int or not -10 <= block["level"] <= 10:
            raise NativeLotBridgeError("NATIVE_BLOCK_LEVEL_INVALID")
        if type(block.get("has_floor")) is not bool:
            raise NativeLotBridgeError("NATIVE_BLOCK_FLOOR_INVALID")
        loops = block.get("loops")
        if not isinstance(loops, list) or len(loops) > 64:
            raise NativeLotBridgeError("NATIVE_BLOCK_LOOPS_INVALID")
        for loop in loops:
            if not isinstance(loop, list) or len(loop) > 1024:
                raise NativeLotBridgeError("NATIVE_SEGMENT_COUNT_INVALID")
            for point in loop:
                if (not isinstance(point, dict) or type(point.get("x")) is not int
                        or type(point.get("z")) is not int
                        or not 0 <= point["x"] <= size["x"]
                        or not 0 <= point["z"] <= size["z"]):
                    raise NativeLotBridgeError("NATIVE_SEGMENT_OUTSIDE_LOT")
    if decoded.get("pool_block_count") != pool_count:
        raise NativeLotBridgeError("NATIVE_POOL_COUNT_MISMATCH")
    return {
        "schema": "betterinstincts.native-lot-bridge-result/v1",
        "source_component_sha256": component_sha,
        "source_container_sha256": bundle_sha,
        "parser_id": decoded["parser"],
        "lot_size": size,
        "block_count": len(blocks),
        "pool_block_count": pool_count,
        "blocks": blocks,
        "native_binary_decoder_invoked": True,
        "geometry_evidence": "THIRD_PARTY_ARCHITECTURE_DECODE_REQUIRES_HOST_AND_GAME_VERSION_VALIDATION",
        "gameplay_certified": False,
        "sims_files_mutated": False,
        "cloud_modified": False,
        "proof_ceiling": "SOURCE_ATTACHED_DECODE_NOT_EA_ENGINE_ROOT_CAUSE_OR_GAMEPLAY_CERT",
    }


def compare_pool_to_wall(decoded: dict, *, wall_block_id: int,
                         pool_block_id: int | None = None) -> dict:
    """Compare attested blueprint pool/wall polygons in the native lot X/Z grid.

    Target wall block identity comes from observed visual or selected native
    evidence; this helper must not decide which wall failed from a screenshot.
    """
    if (not isinstance(decoded, dict)
            or decoded.get("schema") != "betterinstincts.native-lot-bridge-result/v1"):
        raise NativeLotBridgeError("NATIVE_COMPARISON_SOURCE_SCHEMA_INVALID")
    if type(wall_block_id) is not int or not 0 <= wall_block_id <= 65535:
        raise NativeLotBridgeError("NATIVE_TARGET_WALL_ID_INVALID")
    if pool_block_id is not None and (type(pool_block_id) is not int or not 0 <= pool_block_id <= 65535):
        raise NativeLotBridgeError("NATIVE_POOL_ID_INVALID")
    blocks = decoded.get("blocks")
    if not isinstance(blocks, list):
        raise NativeLotBridgeError("NATIVE_COMPARISON_BLOCKS_MISSING")
    candidates = [b for b in blocks if b.get("kind") == "POOL"]
    if pool_block_id is not None:
        candidates = [b for b in candidates if b.get("id") == pool_block_id]
    if len(candidates) != 1:
        raise NativeLotBridgeError("NATIVE_POOL_IDENTITY_AMBIGUOUS")
    targets = [b for b in blocks if b.get("id") == wall_block_id and b.get("kind") == "STANDARD"]
    if len(targets) != 1:
        raise NativeLotBridgeError("NATIVE_TARGET_WALL_ID_NOT_FOUND")
    pool, wall = candidates[0], targets[0]

    def midpoint(block):
        pts = [p for loop in block["loops"] for p in loop]
        if not pts:
            raise NativeLotBridgeError("NATIVE_BLOCK_POLYGON_EMPTY")
        return ((min(p["x"] for p in pts) + max(p["x"] for p in pts)) / 2,
                (min(p["z"] for p in pts) + max(p["z"] for p in pts)) / 2)

    px, pz = midpoint(pool)
    wx, wz = midpoint(wall)
    size = decoded["lot_size"]
    opposite = ((px < size["x"] / 4 and wx > 3 * size["x"] / 4)
                or (wx < size["x"] / 4 and px > 3 * size["x"] / 4)
                or (pz < size["z"] / 4 and wz > 3 * size["z"] / 4)
                or (wz < size["z"] / 4 and pz > 3 * size["z"] / 4))
    dx, dz = abs(px - wx), abs(pz - wz)
    relation = ("OPPOSITE_LOT_REGIONS" if opposite else
                "NEAR_IN_TILE_GRID_NOT_CAUSAL" if max(dx, dz) <= 2 else
                "SEPARATED_NOT_OPPOSITE_QUARTILES")
    return {
        "schema": "betterinstincts.native-pool-wall-relationship/v1",
        "source_component_sha256": decoded["source_component_sha256"],
        "pool_block_id": pool["id"], "wall_block_id": wall["id"],
        "pool_level": pool["level"], "wall_level": wall["level"],
        "wall_has_floor": wall["has_floor"],
        "separation_tiles": {"x": dx, "z": dz},
        "relation": relation,
        "pool_proximity_determined_from": "DECODED_NATIVE_BLOCK_LOOPS_WITH_SELECTED_TARGET",
        "underlying_settings_root_cause": "NOT_ESTABLISHED",
        "requires_independent_host_validation": True,
        "gameplay_certified": False,
        "proof_ceiling": "DECODED_LOT_SPATIAL_RELATION_NOT_ENGINE_CAUSALITY",
    }
