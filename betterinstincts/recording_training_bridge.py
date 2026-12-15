"""Consented recording -> reviewed observations -> deterministic Brain candidate.

This is a read-only data adapter. It is not a ChatGPT attachment API, video
decoder, input recorder, platform agent, Sims autonomy engine, or native cert.
A host supplies an EXPLICIT file and reviewed event sidecar. No network calls.
"""
from __future__ import annotations

from collections import Counter, defaultdict
from hashlib import sha256
import json
from pathlib import Path
import re
import stat
from typing import Callable, Mapping

ROOT = Path(__file__).resolve().parents[1]
ATLAS_PATH = ROOT / "contracts" / "feature-atlas-betterinstincts.v1.json"
VIDEO_EXTENSIONS = frozenset({".mp4", ".m4v", ".mov", ".webm", ".mkv"})
MAX_BYTES = 512 * 1024 * 1024
MAX_SIDECAR_BYTES = 512 * 1024
MAX_EPISODES = 256
MAX_DURATION_MS = 24 * 60 * 60 * 1000
IDENTIFIER = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.:-]{0,95}$")
DIGEST = re.compile(r"^[0-9a-f]{64}$")
COMMIT = re.compile(r"^[0-9a-f]{40}$")
PACKET_SCHEMA = "betterinstincts.recording-training-packet/v1"
ANNOTATION_SCHEMA = "betterinstincts.recording-annotations/v1"


class RecordingBridgeError(ValueError):
    """A failed-closed proof, bounds, consent or identity gate."""


def _id(value: object, field: str) -> str:
    if not isinstance(value, str) or not IDENTIFIER.fullmatch(value):
        raise RecordingBridgeError("INVALID_" + field.upper())
    return value


def _digest(value: object, field: str) -> str:
    if not isinstance(value, str) or not DIGEST.fullmatch(value):
        raise RecordingBridgeError("INVALID_" + field.upper())
    return value


def _canonical(value: object) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode("ascii")


def _sha(value: object) -> str:
    return sha256(_canonical(value)).hexdigest()


def _platform(value: str) -> str:
    _id(value, "platform")
    spec = json.loads(ATLAS_PATH.read_text(encoding="utf-8"))
    if spec.get("schema_version") != "betterinstincts.feature-atlas-projection/v1":
        raise RecordingBridgeError("FEATURE_ATLAS_VERSION_DRIFT")
    if value not in {r["id"] for r in spec.get("platforms", ())}:
        raise RecordingBridgeError("UNKNOWN_PLATFORM")
    return value


def _safe_file(path: Path, max_bytes: int) -> tuple[Path, object]:
    if not 0 < max_bytes <= MAX_BYTES or type(max_bytes) is not int:
        raise RecordingBridgeError("UNBOUNDED_INPUT")
    p = Path(path)
    if p.is_symlink():
        raise RecordingBridgeError("SYMLINK_NOT_ADMITTED")
    meta = p.stat()
    if not stat.S_ISREG(meta.st_mode) or not 0 < meta.st_size <= max_bytes:
        raise RecordingBridgeError("FILE_SIZE_OR_KIND_NOT_ADMITTED")
    return p, meta


def inspect_recording(
    path: Path, *, consent_ref: str, origin_ref: str,
    source: str = "CHATGPT_EXPLICIT_UPLOAD", max_bytes: int = MAX_BYTES,
) -> dict:
    """Inspect only a file explicitly selected by the operator, without copying.

    ChatGPT uploads must already be materialized by the authorized conversation
    file provider. This function cannot reach internal chat history or media.
    """
    _id(consent_ref, "consent_ref")
    _id(origin_ref, "origin_ref")
    if source not in {"CHATGPT_EXPLICIT_UPLOAD", "LOCAL_OPERATOR_FILE"}:
        raise RecordingBridgeError("UNSUPPORTED_RECORDING_SOURCE")
    p, before = _safe_file(path, max_bytes)
    if p.suffix.lower() not in VIDEO_EXTENSIONS:
        raise RecordingBridgeError("UNSUPPORTED_VIDEO_EXTENSION")
    digest = sha256()
    with p.open("rb") as stream:
        signature = stream.read(12)
        if not (
            (p.suffix.lower() in {".mp4", ".m4v", ".mov"} and len(signature) >= 8 and signature[4:8] == b"ftyp")
            or (p.suffix.lower() in {".webm", ".mkv"} and signature.startswith(b"\x1aE\xdf\xa3"))
        ):
            raise RecordingBridgeError("VIDEO_CONTAINER_MAGIC_MISMATCH")
        digest.update(signature)
        count = len(signature)
        while chunk := stream.read(1024 * 1024):
            count += len(chunk)
            if count > max_bytes:
                raise RecordingBridgeError("RECORDING_CHANGED_OR_TOO_LARGE")
            digest.update(chunk)
    after = p.stat()
    if (before.st_size, before.st_mtime_ns, before.st_ino) != (
        after.st_size, after.st_mtime_ns, after.st_ino
    ) or count != before.st_size:
        raise RecordingBridgeError("RECORDING_CHANGED_DURING_READ")
    return {
        "schema": "betterinstincts.recording-inspection/v1",
        "source": source, "origin_ref": origin_ref, "consent_ref": consent_ref,
        "container": p.suffix.lower().lstrip("."),
        "recording_sha256": digest.hexdigest(), "byte_count": count,
        "raw_content_exported": False, "video_frames_decoded": False,
        "proof_ceiling": "CONTAINER_AND_HASH_ONLY_NOT_VISUAL_OR_HOST_PROOF",
    }


def load_annotations(path: Path) -> dict:
    p, _ = _safe_file(path, MAX_SIDECAR_BYTES)
    if p.suffix.lower() != ".json":
        raise RecordingBridgeError("SIDECAR_EXTENSION_INVALID")
    try:
        result = json.loads(p.read_text(encoding="utf-8"))
    except (UnicodeError, json.JSONDecodeError) as exc:
        raise RecordingBridgeError("SIDECAR_JSON_INVALID") from exc
    if not isinstance(result, dict):
        raise RecordingBridgeError("SIDECAR_NOT_OBJECT")
    return result


def training_packet(inspection: Mapping, sidecar: Mapping, *, platform: str, exact_game_build: str,
                    allow_no_reviewed: bool = False) -> dict:
    """Reject uncertain identities; split reviewed examples deterministically.

    A sidecar is a reviewer assertion, not a video decoder or provider proof.
    Holdout items are excluded from the emitted deterministic policy.
    """
    if type(allow_no_reviewed) is not bool:
        raise RecordingBridgeError("INVALID_NO_REVIEWED_MODE")
    if inspection.get("schema") != "betterinstincts.recording-inspection/v1":
        raise RecordingBridgeError("RECORDING_INSPECTION_REQUIRED")
    recording_sha = _digest(inspection.get("recording_sha256"), "recording_sha256")
    _id(inspection.get("consent_ref"), "consent_ref")
    _platform(platform)
    _id(exact_game_build, "exact_game_build")
    if exact_game_build in {"UNKNOWN", "UNVERIFIED"}:
        raise RecordingBridgeError("EXACT_GAME_BUILD_REQUIRED")
    if sidecar.get("schema") != ANNOTATION_SCHEMA or sidecar.get("recording_sha256") != recording_sha:
        raise RecordingBridgeError("SIDECAR_SOURCE_MISMATCH")
    episodes = sidecar.get("episodes")
    if not isinstance(episodes, list) or not 1 <= len(episodes) <= MAX_EPISODES:
        raise RecordingBridgeError("EPISODE_COUNT_UNSAFE")
    # Trial-level holdout is essential for sequence decisions: no part of a
    # human-interrupted or unreviewed attempt may become a training fragment.
    # Legacy episodes without trial_id retain their original partition.
    blocked_trials: set[str] = set()
    for row in episodes:
        if not isinstance(row, dict):
            raise RecordingBridgeError("EPISODE_NOT_OBJECT")
        trial_id = row.get("trial_id")
        if trial_id is not None:
            _id(trial_id, "trial_id")
            if row.get("reviewed") is not True or row.get("player_interrupted") is not False:
                blocked_trials.add(trial_id)
    seen, seen_refs, previous_end, train, holdout, excluded = set(), set(), -1, [], [], []
    for row in episodes:
        if not isinstance(row, dict):
            raise RecordingBridgeError("EPISODE_NOT_OBJECT")
        episode_id = _id(row.get("id"), "episode_id")
        if episode_id in seen:
            raise RecordingBridgeError("DUPLICATE_EPISODE")
        seen.add(episode_id)
        start, end = row.get("start_ms"), row.get("end_ms")
        if not (type(start) is int and type(end) is int and 0 <= start and previous_end <= start < end <= MAX_DURATION_MS):
            raise RecordingBridgeError("EPISODE_CHRONOLOGY_INVALID")
        previous_end = end
        before_ref = _id(row.get("before_ref"), "before_ref")
        after_ref = _id(row.get("after_ref"), "after_ref")
        if before_ref == after_ref:
            raise RecordingBridgeError("SAME_BEFORE_AFTER_EVIDENCE")
        if before_ref in seen_refs or after_ref in seen_refs:
            raise RecordingBridgeError("EVIDENCE_REUSED_ACROSS_EPISODES")
        seen_refs.update((before_ref, after_ref))
        trial_id = row.get("trial_id")
        if trial_id in blocked_trials:
            excluded.append({"id": episode_id, "reason": "TRIAL_NOT_FULLY_REVIEWED"})
            continue
        if row.get("player_interrupted") is not False:
            excluded.append({"id": episode_id, "reason": "PLAYER_OR_UNKNOWN_INTERRUPTION"})
            continue
        if row.get("reviewed") is not True:
            excluded.append({"id": episode_id, "reason": "REVIEW_REQUIRED"})
            continue
        review_ref = _id(row.get("review_ref"), "review_ref")
        example = {
            "id": episode_id, "start_ms": start, "end_ms": end,
            "scene": _id(row.get("scene"), "scene"),
            "event": _id(row.get("event"), "event"),
            "outcome": _id(row.get("outcome"), "outcome"),
            "review_ref": review_ref,
            "before_ref": before_ref, "after_ref": after_ref,
        }
        # Group every episode from the same trial into the same partition.
        # A review's exact trial identity is included in the packet digest.
        partition_id = episode_id
        if trial_id is not None:
            example["trial_id"] = trial_id
            partition_id = "trial:" + trial_id
        bucket = int(sha256((recording_sha + ":" + partition_id).encode("ascii")).hexdigest(), 16) % 5
        (holdout if bucket == 0 else train).append(example)
    if not train and not holdout and not allow_no_reviewed:
        raise RecordingBridgeError("NO_REVIEWED_EXAMPLES")
    packet = {
        "schema": PACKET_SCHEMA, "recording_sha256": recording_sha,
        "consent_ref": inspection["consent_ref"],
        "platform": platform, "exact_game_build": exact_game_build,
        "train": train, "holdout": holdout, "excluded": excluded,
        "execute_allowed": False, "control_permit": None,
        "training_stage": ("REVIEWED_ANNOTATION_CANDIDATE_NOT_PROVIDER_VERIFIED"
                           if train or holdout else "REVIEW_REQUIRED_NO_REVIEWED_EPISODES"),
        "proof_ceiling": "OFFLINE_CODE_READY_NOT_HOST_OR_GAMEPLAY",
    }
    packet["packet_sha256"] = _sha(packet)
    return packet


def render_advisory_policy(packet: Mapping) -> str:
    """Generate deterministic pure Python from TRAINING observations only.

    Strangler worker may test this code; it cannot click, patch, or run the game.
    """
    if packet.get("schema") != PACKET_SCHEMA or packet.get("execute_allowed") is not False:
        raise RecordingBridgeError("UNADMITTED_TRAINING_PACKET")
    contents = dict(packet)
    expected = contents.pop("packet_sha256", None)
    if expected != _sha(contents):
        raise RecordingBridgeError("TRAINING_PACKET_TAMPERED")
    counts: dict[tuple[str, str], Counter] = defaultdict(Counter)
    for row in contents["train"]:
        counts[(_id(row["scene"], "scene"), _id(row["event"], "event"))][_id(row["outcome"], "outcome")] += 1
    rules = {key: sorted(counter.items(), key=lambda item: (-item[1], item[0]))[0][0]
             for key, counter in sorted(counts.items())}
    return (
        '"""Generated offline advisory outcomes; NO game or desktop authority."""\n'
        + "RULES = " + repr(rules) + "\n\n"
        + "def propose(scene: str, event: str) -> str | None:\n"
        + "    return RULES.get((scene, event))\n"
    )


def generated_code_sha256(packet: Mapping) -> str:
    return sha256(render_advisory_policy(packet).encode("utf-8")).hexdigest()


def terminal_gate(packet: Mapping, claimed: Mapping, provider_reader: Callable[[str], Mapping] | None,
                  *, source_commit: str) -> dict:
    """Require independent provider READBACK; input claims never self-certify.

    An authenticated host/provider owns provider_reader. Synthetic test readers
    prove checker behavior, NOT any real provider/EA installation or API access.
    Only the recording->training pipeline can pass here, not Sims gameplay.
    """
    hold = lambda reason: {"state": "HOLD", "reason": reason, "gameplay_certified": False}
    if not isinstance(packet, Mapping) or packet.get("schema") != PACKET_SCHEMA:
        return hold("PACKET_INVALID")
    # A review-needed timeline is useful for diagnosis but MUST NOT become
    # a provider-accepted training or decision-data result.
    if not packet.get("train") and not packet.get("holdout"):
        return hold("NO_REVIEWED_EVIDENCE")
    try:
        policy_sha = generated_code_sha256(packet)
        if not isinstance(source_commit, str) or not COMMIT.fullmatch(source_commit):
            return hold("SOURCE_COMMIT_UNPINNED")
        if not isinstance(claimed, Mapping):
            return hold("CLAIM_INVALID")
        receipt_id = _id(claimed.get("receipt_id"), "receipt_id")
        platform = _platform(packet["platform"])
    except (RecordingBridgeError, OSError, KeyError, TypeError, ValueError):
        return hold("SOURCE_PACKET_OR_PLATFORM_INVALID")
    required = {
        "receipt_id": receipt_id,
        "platform": platform,
        "recording_sha256": packet["recording_sha256"],
        "packet_sha256": packet["packet_sha256"],
        "generated_code_sha256": policy_sha,
        "exact_game_build": packet["exact_game_build"],
        "source_commit": source_commit,
        "effect_class": "READ_ONLY",
        "observed_status": "REVIEWED_EVIDENCE_STAGED",
    }
    if any(claimed.get(k) != v for k, v in required.items()):
        return hold("CLAIM_SOURCE_OR_EFFECT_MISMATCH")
    if provider_reader is None or not callable(provider_reader):
        return hold("INDEPENDENT_PROVIDER_READER_REQUIRED")
    try:
        observed = provider_reader(receipt_id)
    except Exception:
        return hold("PROVIDER_READBACK_FAILED")
    if not isinstance(observed, Mapping):
        return hold("PROVIDER_READBACK_INVALID")
    if any(observed.get(k) != v for k, v in required.items()):
        return hold("PROVIDER_READBACK_MISMATCH")
    if observed.get("provider_receipt_id") is None or not IDENTIFIER.fullmatch(str(observed["provider_receipt_id"])):
        return hold("PROVIDER_TRANSACTION_NOT_IDENTIFIED")
    if observed.get("readback_method") != "AUTHENTICATED_PROVIDER_LOOKUP":
        return hold("PROVIDER_AUTHENTICATION_UNPROVEN")
    return {
        "state": "PASS_PROVIDER_RECORDING_PIPELINE_ONLY",
        "receipt_id": receipt_id, "provider_receipt_id": observed["provider_receipt_id"],
        "platform": platform, "source_commit": source_commit,
        "recording_sha256": packet["recording_sha256"],
        "packet_sha256": packet["packet_sha256"],
        "generated_code_sha256": policy_sha,
        "proof_ceiling": "PROVIDER_RECORDING_READBACK_NOT_HOST_EFFECT_OR_GAMEPLAY_CERT",
        "gameplay_certified": False, "control_permit": None,
    }
