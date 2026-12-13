"""Explicit-file Sims 4 lot/custom-content inspection; no game, network or profile effects.

Only ZIP transport structure and component hashes are inspected. Sims .blueprint
is not decoded: a lot-floor/room map must come from a separate verified adapter.
"""
from __future__ import annotations

from collections import Counter
import hashlib
import json
import re
import stat
import zipfile
from pathlib import Path, PurePosixPath
from typing import BinaryIO

ROOT = Path(__file__).resolve().parents[1]
CONTRACT = ROOT / "contracts" / "lot-artifact-intake.v1.json"
KINDS = {
    ".blueprint": "LOT_BLUEPRINT", ".trayitem": "TRAY_RECORD", ".bpi": "LOT_IMAGE",
    ".room": "ROOM_BINARY", ".rmi": "ROOM_IMAGE", ".package": "CUSTOM_CONTENT_PACKAGE",
    ".ts4script": "SCRIPT_MOD_QUARANTINE",
}
MAX_INPUT = 134_217_728
MAX_MEMBER = 67_108_864
MAX_TOTAL = 268_435_456
MAX_COUNT = 256
MAX_RATIO = 100
HEX = re.compile(r"^[0-9a-f]{64}$")


class LotArtifactError(ValueError):
    pass


def load_contract(path: Path = CONTRACT) -> dict:
    path = Path(path)
    if path.is_symlink() or not path.is_file() or path.stat().st_size > 32_768:
        raise LotArtifactError("LOT_INTAKE_CONTRACT_UNSAFE")
    cfg = json.loads(path.read_text(encoding="utf-8"))
    if cfg.get("schema") != "betterinstincts.lot-artifact-intake/v1":
        raise LotArtifactError("LOT_INTAKE_CONTRACT_INVALID")
    return cfg


def _input_file(path: Path) -> None:
    if path.is_symlink() or not path.is_file():
        raise LotArtifactError("INPUT_FILE_NOT_REGULAR")
    if not 0 < path.stat().st_size <= MAX_INPUT:
        raise LotArtifactError("INPUT_SIZE_REJECTED")
    if path.name.startswith(".") or path.suffix.lower() not in set(KINDS) | {".zip"}:
        raise LotArtifactError("INPUT_KIND_REJECTED")
    # Never infer any permission to open protected game save slots.
    if path.name.lower().startswith("slot_") and ".save" in path.name.lower():
        raise LotArtifactError("PROTECTED_GAME_SAVE_FORBIDDEN")


def _safe_entry(raw: str) -> str:
    if (not isinstance(raw, str) or not raw or len(raw) > 240 or "\\" in raw or
            "\x00" in raw or ":" in raw or raw.startswith("/") or raw.startswith("~")):
        raise LotArtifactError("ZIP_ENTRY_PATH_UNSAFE")
    parts = PurePosixPath(raw).parts
    if not parts or any(part in {"..", ".", ""} or part.startswith(".") for part in parts):
        raise LotArtifactError("ZIP_ENTRY_PATH_UNSAFE")
    if any(len(part) > 100 for part in parts):
        raise LotArtifactError("ZIP_ENTRY_PATH_UNSAFE")
    if raw.endswith("/"):
        return raw
    if PurePosixPath(raw).suffix.lower() not in KINDS:
        raise LotArtifactError("ZIP_ENTRY_TYPE_UNSUPPORTED")
    return raw


def _digest_stream(stream: BinaryIO, expected: int, *, max_bytes: int) -> str:
    hasher = hashlib.sha256()
    total = 0
    while chunk := stream.read(1024 * 1024):
        total += len(chunk)
        if total > max_bytes:
            raise LotArtifactError("DECOMPRESSED_SIZE_BUDGET_EXCEEDED")
        hasher.update(chunk)
    if total != expected:
        raise LotArtifactError("COMPONENT_SIZE_MISMATCH")
    return hasher.hexdigest()


def _row(name: str, size: int, digest: str) -> dict:
    return {"name": name, "bytes": size, "sha256": digest,
            "kind": KINDS[PurePosixPath(name).suffix.lower()]}



def _varint(data: bytes, cursor: int) -> tuple[int, int]:
    number = 0
    for index in range(10):
        if cursor >= len(data):
            raise LotArtifactError("TRAY_PROTOBUF_TRUNCATED")
        digit = data[cursor]
        cursor += 1
        if index == 9 and digit > 1:
            raise LotArtifactError("TRAY_PROTOBUF_OVERFLOW")
        number |= (digit & 0x7f) << (7 * index)
        if not (digit & 0x80):
            return number, cursor
    raise LotArtifactError("TRAY_PROTOBUF_OVERFLOW")


def _fields(data: bytes) -> dict[int, list[tuple[int, int | bytes]]]:
    if len(data) > 1_048_576:
        raise LotArtifactError("TRAY_METADATA_SIZE_LIMIT")
    result: dict[int, list[tuple[int, int | bytes]]] = {}
    offset = count = 0
    while offset < len(data):
        count += 1
        if count > 2048:
            raise LotArtifactError("TRAY_METADATA_FIELD_COUNT_LIMIT")
        key, offset = _varint(data, offset)
        number, wire = key >> 3, key & 7
        if number == 0:
            raise LotArtifactError("TRAY_PROTOBUF_FIELD_ZERO")
        if wire == 0:
            value, offset = _varint(data, offset)
        elif wire in (1, 5):
            size = 8 if wire == 1 else 4
            if offset + size > len(data):
                raise LotArtifactError("TRAY_PROTOBUF_TRUNCATED")
            value = int.from_bytes(data[offset:offset + size], "little")
            offset += size
        elif wire == 2:
            size, offset = _varint(data, offset)
            if size > 1_048_576 or offset + size > len(data):
                raise LotArtifactError("TRAY_PROTOBUF_LENGTH_INVALID")
            value = data[offset:offset + size]
            offset += size
        else:
            raise LotArtifactError("TRAY_PROTOBUF_WIRE_UNSUPPORTED")
        result.setdefault(number, []).append((wire, value))
    return result


def _first(fields: dict, number: int, wire: int):
    for kind, value in fields.get(number, []):
        if kind == wire:
            return value
    return None


def parse_trayitem_metadata(raw: bytes) -> dict:
    """Read EA Exchange lot identity/size fields, not blueprint coordinates.

    Field numbers follow the game-shipped Exchange protobuf schema, as also
    documented by MIT-licensed TrayTrim (stixez). This is a separate bounded
    parser and does not independently attest game geometry.
    """
    if len(raw) < 8 or len(raw) > 1_048_576:
        raise LotArtifactError("TRAYITEM_SIZE_UNSUPPORTED")
    version = int.from_bytes(raw[:4], "little")
    length = int.from_bytes(raw[4:8], "little")
    if version != 0 or length < 2 or length + 8 > len(raw):
        raise LotArtifactError("TRAYITEM_HEADER_UNSUPPORTED")
    fields = _fields(raw[8:8 + length])
    typ = _first(fields, 2, 0)
    if typ not in (1, 2, 3):
        raise LotArtifactError("TRAYITEM_KIND_UNKNOWN")
    title = _first(fields, 4, 2)
    if title is not None:
        try:
            label = title.decode("utf-8", errors="strict")[:120]
        except UnicodeDecodeError as exc:
            raise LotArtifactError("TRAYITEM_LABEL_INVALID") from exc
    else:
        label = None
    dims = None
    specific = _first(fields, 10, 2)
    if specific is not None and typ == 2:
        wrapper = _fields(specific)
        lot = _first(wrapper, 1, 2)
        if lot is not None:
            details = _fields(lot)
            width, depth = _first(details, 2, 0), _first(details, 3, 0)
            if type(width) is int and type(depth) is int and 4 <= width <= 128 and 4 <= depth <= 128:
                dims = {"width": width, "depth": depth}
    return {
        "item_kind": {1: "HOUSEHOLD", 2: "LOT", 3: "ROOM"}[typ],
        "label": label,
        "lot_dimensions": dims,
        "metadata_proof": "TRAYITEM_EXCHANGE_FIELDS_NOT_BLUEPRINT_GEOMETRY",
    }


def _maybe_metadata(raw: bytes) -> dict | None:
    try:
        return parse_trayitem_metadata(raw)
    except LotArtifactError:
        return None


def _read_zip(path: Path) -> list[dict]:
    rows: list[dict] = []
    seen: set[str] = set()
    total = 0
    try:
        with zipfile.ZipFile(path, "r", allowZip64=False) as bundle:
            infos = bundle.infolist()
            if len(infos) > MAX_COUNT:
                raise LotArtifactError("ZIP_MEMBER_LIMIT_EXCEEDED")
            for info in infos:
                name = _safe_entry(info.filename)
                if info.is_dir():
                    continue
                mode = (info.external_attr >> 16) & 0xFFFF
                if stat.S_IFMT(mode) == stat.S_IFLNK:
                    raise LotArtifactError("ZIP_SYMLINK_REJECTED")
                key = name.casefold()
                if key in seen:
                    raise LotArtifactError("ZIP_DUPLICATE_CASEFOLD_NAME")
                seen.add(key)
                if info.flag_bits & 0x1:
                    raise LotArtifactError("ZIP_ENCRYPTED_REJECTED")
                if info.file_size > MAX_MEMBER or info.file_size == 0:
                    raise LotArtifactError("ZIP_MEMBER_SIZE_REJECTED")
                if info.compress_size == 0 or info.file_size > info.compress_size * MAX_RATIO:
                    raise LotArtifactError("ZIP_COMPRESSION_RATIO_REJECTED")
                total += info.file_size
                if total > MAX_TOTAL:
                    raise LotArtifactError("ZIP_TOTAL_UNCOMPRESSED_BUDGET")
                with bundle.open(info, "r") as reader:
                    digest = _digest_stream(reader, info.file_size, max_bytes=MAX_MEMBER)
                row = _row(name, info.file_size, digest)
                if PurePosixPath(name).suffix.lower() == ".trayitem" and info.file_size <= 1_048_576:
                    with bundle.open(info, "r") as read_meta:
                        row["tray_metadata"] = _maybe_metadata(read_meta.read(1_048_577))
                rows.append(row)
    except (zipfile.BadZipFile, zipfile.LargeZipFile, RuntimeError, OSError) as exc:
        raise LotArtifactError("ZIP_CONTENT_INVALID") from exc
    if not rows:
        raise LotArtifactError("ZIP_HAS_NO_SUPPORTED_FILES")
    return rows


def _read_single(path: Path) -> dict:
    with path.open("rb") as reader:
        row = _row(path.name, path.stat().st_size,
                   _digest_stream(reader, path.stat().st_size, max_bytes=MAX_INPUT))
    if path.suffix.lower() == ".trayitem" and path.stat().st_size <= 1_048_576:
        row["tray_metadata"] = _maybe_metadata(path.read_bytes())
    return row


def _directory_rows(path: Path) -> list[dict]:
    if path.is_symlink() or not path.is_dir():
        raise LotArtifactError("DIRECTORY_NOT_REGULAR")
    entries = sorted(path.iterdir(), key=lambda p: p.name.casefold())
    if len(entries) > MAX_COUNT:
        raise LotArtifactError("DIRECTORY_MEMBER_LIMIT")
    if not entries:
        raise LotArtifactError("DIRECTORY_EMPTY")
    seen: set[str] = set()
    rows: list[dict] = []
    total = 0
    for file in entries:
        if file.is_symlink() or not file.is_file() or file.suffix.lower() not in KINDS:
            raise LotArtifactError("DIRECTORY_CONTAINS_UNSUPPORTED_ITEM")
        key = file.name.casefold()
        if key in seen:
            raise LotArtifactError("DIRECTORY_DUPLICATE_CASEFOLD")
        seen.add(key)
        if not 0 < file.stat().st_size <= MAX_MEMBER:
            raise LotArtifactError("DIRECTORY_FILE_SIZE_REJECTED")
        total += file.stat().st_size
        if total > MAX_TOTAL:
            raise LotArtifactError("DIRECTORY_TOTAL_BUDGET")
        rows.append(_read_single(file))
    return rows


def inspect(source: str | Path) -> dict:
    """Explicit archive, file or single directory; no recursive game discovery."""
    path = Path(source).expanduser()
    if path.is_dir() and not path.is_symlink():
        rows = _directory_rows(path)
        source_type = "EXPLICIT_DIRECTORY"
        # Deterministic inventory digest, not a claim about native EA item ID.
        encoded = json.dumps(rows, sort_keys=True, separators=(",", ":")).encode("utf-8")
        digest = hashlib.sha256(encoded).hexdigest()
    else:
        _input_file(path)
        source_type = "EXPLICIT_ZIP" if path.suffix.lower() == ".zip" else "EXPLICIT_FILE"
        if source_type == "EXPLICIT_ZIP":
            rows = _read_zip(path)
        else:
            rows = [_read_single(path)]
        with path.open("rb") as stream:
            digest = _digest_stream(stream, path.stat().st_size, max_bytes=MAX_INPUT)
    kinds = Counter(row["kind"] for row in rows)
    blueprints = kinds["LOT_BLUEPRINT"]
    trayitems = kinds["TRAY_RECORD"]
    images = kinds["LOT_IMAGE"]
    if blueprints > 1 or trayitems > 1:
        status = "AMBIGUOUS_MULTIPLE_LOTS"
    elif blueprints == trayitems == 1 and images >= 1:
        status = "CANDIDATE_COMPLETE_LOT_BUNDLE"
    elif blueprints or trayitems or images:
        status = "INCOMPLETE_TRAY_LOT_COMPONENTS"
    elif kinds["CUSTOM_CONTENT_PACKAGE"] or kinds["SCRIPT_MOD_QUARANTINE"]:
        status = "CUSTOM_CONTENT_REVIEW_REQUIRED"
    else:
        status = "NOT_A_VERIFIED_LOT"
    return {
        "schema": "betterinstincts.lot-artifact-inspection/v1",
        "source_type": source_type, "source_sha256": digest, "bundle_status": status,
        "component_count": len(rows), "components": rows, "file_kind_counts": dict(kinds),
        "tray_lot_metadata": next((row.get("tray_metadata") for row in rows
                                  if row["kind"] == "TRAY_RECORD" and row.get("tray_metadata")), None),
        "native_geometry_state": "NOT_DECODED", "floor_grid": None, "pool_wall_relation": None,
        "safe_to_auto_install": False, "writes_to_sims": False,
        "proof_ceiling": "COMPONENT_INVENTORY_ONLY_NOT_LOT_GEOMETRY",
    }
