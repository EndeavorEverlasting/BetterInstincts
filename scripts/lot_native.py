"""Explicit opt-in decoding of Sims 4 lot architecture from original ZIP/blueprint.

Requires the pinned .NET decoder restored by the local operator. No game
writes, no auto detection, no provider token or background service.
"""
from __future__ import annotations

import argparse
import json

from betterinstincts.lot_artifact_intake import LotArtifactError
from betterinstincts.native_lot_bridge import NativeLotBridgeError, decode_explicit


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", required=True,
                        help="Explicit file path: single original blueprint or one-lot ZIP")
    args = parser.parse_args(argv)
    try:
        print(json.dumps(decode_explicit(args.source), sort_keys=True, indent=2))
        return 0
    except (NativeLotBridgeError, LotArtifactError, OSError) as exc:
        code = str(exc)
        if not code or "/" in code or "\\" in code or len(code) > 120:
            code = "NATIVE_LOT_DECODER_REJECTED"
        print(json.dumps({"state": "READ_ONLY_DECODER_FAILED", "code": code}))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
