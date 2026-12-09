"""Read-only first-party mod manager; no installation or game authority."""
import argparse
import json
from datetime import date
from pathlib import Path
from betterinstincts.mod_manager import scan, compare_reports

MAX_JSON_BYTES = 32 * 1024**2


def read_json(path):
    with Path(path).open('rb') as stream:
        data = stream.read(MAX_JSON_BYTES + 1)
    if len(data) > MAX_JSON_BYTES:
        raise ValueError('INPUT_BUDGET_EXCEEDED')
    return json.loads(data)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--mods-root', required=True)
    parser.add_argument('--catalog', required=True)
    parser.add_argument('--game-build', required=True)
    parser.add_argument('--platform', choices=['windows', 'mac'], required=True)
    parser.add_argument('--pack', action='append', default=[])
    parser.add_argument('--as-of', default=date.today().isoformat())
    parser.add_argument('--previous')
    parser.add_argument('--focus-mod', default='betterinstincts')
    args = parser.parse_args(argv)
    try:
        result = scan(args.mods_root, read_json(args.catalog), build=args.game_build,
                      platform=args.platform, packs=args.pack, as_of=args.as_of, focus_mod_id=args.focus_mod)
        if args.previous:
            result['identity_changes'] = compare_reports(read_json(args.previous), result)
    except (ValueError, OSError, KeyError, TypeError, AttributeError, OverflowError):
        print(json.dumps({'status': 'BLOCKED', 'code': 'INVALID_OR_UNREADABLE_INPUT'}))
        return 2
    print(json.dumps(result, sort_keys=True, indent=2))
    return 0 if result['coexistence'] == 'NO_STATIC_BLOCKER_OBSERVED' else 1


if __name__ == '__main__':
    raise SystemExit(main())
