"""Explicit opt-in decoding of Sims 4 lot architecture from original ZIP/blueprint.

Requires the pinned .NET decoder restored by the local operator. No game
writes, no auto detection, no provider token or background service.
"""
from __future__ import annotations

import argparse
import json

from betterinstincts.lot_artifact_intake import LotArtifactError
from betterinstincts.native_lot_bridge import NativeLotBridgeError, decode_explicit, compare_pool_to_wall


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", required=True,
                        help="Explicit file path: single original blueprint or one-lot ZIP")
    parser.add_argument("--wall-block-id", type=int,
                        help="Optional selected target wall block ID; no automatic inference of failed wall")
    parser.add_argument("--pool-block-id", type=int,
                        help="Required only if multiple pools; omit when one decoded pool block")
    args = parser.parse_args(argv)
    try:
        decoded = decode_explicit(args.source)
        report = (compare_pool_to_wall(decoded, wall_block_id=args.wall_block_id,
                                       pool_block_id=args.pool_block_id)
                  if args.wall_block_id is not None else decoded)
        print(json.dumps(report, sort_keys=True, indent=2))
        return 0
    except (NativeLotBridgeError, LotArtifactError, OSError) as exc:
        code = str(exc)
        if not code or "/" in code or "\\" in code or len(code) > 120:
            code = "NATIVE_LOT_DECODER_REJECTED"
        print(json.dumps({"state": "READ_ONLY_DECODER_FAILED", "code": code}))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
