# Privacy sovereignty: deterministic BIP certification tooling

Owned by [issue #377](https://github.com/EndeavorEverlasting/BetterInstincts/issues/377); extends, not replaces, `docs/PRIVACY_SOVEREIGNTY.md`, `scripts/privacy_guard.py` or the OS-local installation profile owner. External agents must not infer policy from a readme alone; use the machine contract `contracts/privacy-certification.v1.json` and `.claude/skills/privacy-certification/SKILL.md`.

## Agent-ready commands

| Command | Effect | What it proves |
| --- | --- | --- |
| `python -m scripts.privacy_certification preflight` | Composed read-only source gate | Requires safe hook config, feature branch, synthetic canaries and tracked/staged/outgoing Git review; leaves host unproved |
| `python -m scripts.privacy_certification doctor` | Read-only | Required source/config presence and Git-hook setting, never local Claude activation |
| `python -m scripts.privacy_certification canary` | Synthetic-only, no host read | Bounded synthetic denials/permits, never live hook invocation |
| `python -m scripts.privacy_certification benchmark --iterations 20` | Synthetic-only, bounded in-process evaluation | Tool canary p50/p95/p99 microsecond latency, not Claude/Windows latency |
| `python -m unittest tests.test_privacy_certification tests.test_privacy_guard -v` | Repository tests | Guard regressions only |
| `python -m scripts.privacy_guard diagnose-tracked` | Read-only source diagnostic | Bounded tracked-file ordinal, failure category and count; never filename or matched data |
| `python -m scripts.privacy_certification publication` | Git read-only | Scans tracked/staged blobs and outgoing commits; no provider API protection claim |
| `python -m scripts.privacy_certification receipt --receipt-file LOCAL_JSON` | Read-only | Rejects unknown/public free-text metadata |

## Policy and proof states

`doctor` checks nine covered tool names, requires `onFailure: block` and a compatible command/argv, verifies `.githooks` local configuration, and distinguishes a feature checkout from main. `git config --local core.hooksPath .githooks` is local to one checkout and MUST NOT be silently substituted for a Windows host command run by someone else. Failure is not permission to bypass the guard.

`benchmark` is capped at 100 in-process iterations and must not be used as a substitute for genuine model/Windows performance telemetry. `canary` never loads personal files or saves; it exercises the Python handler with synthetic event data. For Claude host activation, read `claude doctor` and `/status`, then observe a **real** synthetic denied and permitted tool call on the exact Windows host. Unavailable host remains `NOT_OBSERVED`.

Public receipts are strictly typed and contain no free text, path, name, timestamp, host ID or user-specific hash. Valid fields: `phase`, `outcome`, `scope`, `privacy`, `checked`, `passed`. Host/gameplay PASS cannot be self-attested. Scan and verify public issue/PR/comment bodies independently before publishing. Do not claim a private-profile isolation guarantee from one scanner or cloud CI.

## Regressions to preserve

Reject malformed or skipped project hooks, missing `onFailure`, missing tool coverage, wrong Git hooks path, private reads/writes, credentials, shell publication attempts, arbitrary public-receipt fields, forged host/gameplay PASS, outgoing add-then-delete commits, and direct provider-export gaps. Preserve normal file reads, synthetic fixtures and bounded offline development. Tests must not contain real operator values.

## CI, version and atlas integration

CI runs `python -m scripts.privacy_guard ci-range --base-ref PROVIDER_BASE_SHA` from GitHub's immutable PR/push revision and replays the synthetic source tests. This is a post-upload backstop, never proof of pre-upload prevention. Claude Code must support `onFailure: block` (official support requires v2.1.295+); verify the actual installed version and `/status` on the operator host before claiming enforcement. The existing Feature Atlas work is owned by issue #362 and PR #359; project only this toolkit's verified statuses and next gates into that owner, never personal preferences, raw captures or fabricated host PASS.

## Historical operator-path remediation boundary

The first pathless CI audit identified six legacy tracked source references to an OS-local operator home path (five plan/handoff artifacts and one adversarial test fixture). The current candidate replaces the old location with `${BETTERINSTINCTS_REPO_ROOT}` in planning artifacts and constructs a wholly synthetic runtime-only path in the regression. Resolving the actual local checkout should use `git rev-parse --show-toplevel` on the authorized host, not a remembered user's home path.

These current-tree edits **do not remove earlier Git history, forks, archive refs, or provider caches**. Historical exposure is a separate security-governed remediation requiring an exact scope, recoverable archive, authorization and independent provider verification. Do not republish, quote or copy the original identifying values into a new issue, PR, log, test or model prompt.
