---
name: privacy-certification
description: Run deterministic BetterInstincts privacy sovereignty preflight, synthetic canaries, publication scanner, and safe receipts before Claude BIP live certification and before posting to GitHub.
---

# BetterInstincts privacy certification

First load `AGENTS.md`, `CLAUDE.md`, `docs/PRIVACY_SOVEREIGNTY.md`, `contracts/privacy-sovereignty.v1.json` and `contracts/privacy-certification.v1.json`. Retain existing player/save/OS OFF gates.

## Deterministic commands

Run from the repository root, on the exact scoped feature checkout. Do not open the operator's private profile, credentials, game saves, screenshots, sessions or trace logs to construct these tests.

```sh
python -m scripts.privacy_certification preflight
python -m scripts.privacy_certification doctor
python -m scripts.privacy_certification canary
python -m scripts.privacy_certification benchmark --iterations 20
python -m unittest tests.test_privacy_guard tests.test_privacy_certification -v
python -m scripts.privacy_certification publication
python -m scripts.privacy_guard diagnose-tracked
```

`preflight` is the one-command read-only source entrypoint: doctor → synthetic canary → tracked/staged/outgoing Git scan. It requires installed local Git hooks on a feature branch, then reports the actual host hook canary as a separate next gate; a green source preflight cannot establish installed-host privacy.

The benchmark reports bounded in-process synthetic p50/p95/p99 latency only, never real Claude latency or Windows host proof. `diagnose-tracked` is a read-only pathless diagnostic: it emits only an ordinal per tracked source and a violation category. Never publish raw file bytes or operator paths to diagnose a failure. The checker emits bounded reason codes, not matched content. If `doctor` says hooks are not installed, stop *publication*; report `GIT_HOOKS_NOT_INSTALLED`, rather than disabling the hook. The operator or authorized local host may configure `git config --local core.hooksPath .githooks` in that checkout. The agent must not modify global Git or Claude preferences.

Use the original Git hooks for stage/commit/push; `publication` checks all tracked and pending Git blobs plus outgoing commits. It does NOT approve raw issue/PR/comment bodies: those need controlled receipts and provider-level review. Run `receipt --receipt-file LOCAL_JSON` only on an explicitly structured document using the machine-contract allowlist; unknown fields must reject.

For real local Claude activation, verify `/status` and `claude doctor`, check current project settings and actual tool-hook execution, then attempt one synthetic denied read and one synthetic permitted read. A `canary` PASS alone is **source-only**. Keep SOURCE, HOST, GAMEPLAY states distinct. If host is inaccessible, continue source checks and report host `NOT_OBSERVED`. Never copy private values into the repository, model input, issue comments or the final narrative.
