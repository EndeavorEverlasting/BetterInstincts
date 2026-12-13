# BIMM optional-pack evidence and graceful capability fallback — #405

**Source-only candidate, stacked on #370 → #367 → #365 → #357.** This does not install or launch a Sims 4 game module, independently detect a player's DLC, or certify any game build. It is a bounded policy and read-only capability-evaluation implementation; #360/#376 remain responsible for native game host evidence.

## Correction and provenance

On December 13, 2026, the operator confirmed they own *Businesses & Hobbies* after an assistant repeatedly treated ownership as a prerequisite for diagnosing bright-pink Build Mode outlines. The user did not ask to audit DLC entitlement. The unnecessary question was a **false troubleshooting gate** and must not recur.

There are three separate contexts:

1. **Gameplay assistance**: presume the user has relevant packs when giving general directions, including this gym/Build Mode question. Do not ask "Do you own [pack]?" unless a true unresolved causal dependency remains after reviewing the supplied screenshot, prior answer and available evidence. Do not confuse a screenshot of a UI variant with an independently authenticated license or DLC entitlement.
2. **Mod runtime**: recognize enabled DLC only from a supported, consented, read-only game-specific adapter or explicitly labeled player report. Omitted data is **UNKNOWN**, not proof that zero DLC is installed. A failed adapter does not stop the base mod or Sims.
3. **Release installation**: continue BIMM's existing exact four-field build, platform, release-level required-pack, dependency, ownership, hash, stopped-game and explicit admission gates. A conversational assumption or module availability report is **never** a release-install, automatic reconciliation or gameplay permission.

The machine policy owner is `contracts/bimm-pack-posture.v1.json`; the pure evaluator is `betterinstincts/pack_capabilities.py`. The evaluator's claims are **SOURCE ONLY**, not host proof.

## Runtime capability behavior

| Condition | Base game/core mod | Pack-dependent optional module | Evidence result |
| --- | --- | --- | --- |
| Pack data not observed | Continue | Disable/pause only optional feature until observation | `DISABLED_PENDING_PACK_EVIDENCE` |
| Explicit empty observed/reported pack set | Continue | Disable only those requiring a pack | `DISABLED_MISSING_OPTIONAL_PACKS` |
| Some DLC reported | Continue | Enable eligible features; keep missing ones off | `AVAILABLE_WITH_PACK_EVIDENCE_NOT_GAME_CERTIFIED` / missing |
| Pack probe fails | Continue | Hold only dependent modules | `ADAPTER_FAILED_NO_PACK_ASSERTION` |
| No optional pack requirement | Continue | Core capability available | `AVAILABLE_CORE` |

"Enable" above is an **advisory feature-capability** result, not proof that a native EA script hook has loaded or run. A release whose package bytes truly require missing DLC must still be rejected by the guarded **release-level** installer; do not load it experimentally, silently strip files, delete existing mods, or compromise protected saves. Runtime gracefully retaining the base game does not override exact-patch safety.

## Read-only evidence query

The CLI exposes a player/developer capability preview without demanding a Sims install path or asking for DLC ownership. Omitted `--pack` is unknown; a confirmed zero set requires a distinct explicit flag:

```sh
python -m scripts.bimm capabilities --feature pool_arcade=EP01 --feature arcade_addon=EP01,GP02
python -m scripts.bimm --pack EP01 capabilities --feature pool_arcade=EP01
python -m scripts.bimm capabilities --confirm-no-packs --feature pool_arcade=EP01
```

The command always includes a base `core` capability, writes no game files, and never installs, removes or reconciles mods. The `--pack` values are player-reported, not independently game-observed. Future native code can call `evaluate_from_probe(features, admitted_adapter)` after its read-only observation is genuinely available, preserving UNKNOWN after probe failures. The adapter must be sourced from inspected EA/game-specific interfaces with independent local Windows/macOS proof before promotion; no unauthorized license, filesystem, registry or process discovery is allowed.

## Regression and provenance gates

```sh
python -m unittest -v tests.test_pack_capabilities
python -m scripts.semantic_preflight --consultation contracts/consultations/BI-BIMM-PACK-PROVENANCE-20261213.v1.json --operation repo_mutation --file betterinstincts/pack_capabilities.py --file scripts/bimm.py --file tests/test_pack_capabilities.py --file AGENTS.md
python -m scripts.check_native_gameplay_authority --base-ref <the exact branch base SHA>
```

The regression suite deliberately covers base without packs, partial and full packs, unknown versus confirmed empty, malformed/assumed evidence, adapter exception, no filesystem reads, CLI behavior and no installed/game-certified authority. Existing BIMM Mod Health, dependency planning and installer suites remain regression owners for exact-build and release-level DLC admission.

**Independent verification still needed:** exact-head provider CI; PR stack review and authorized merge; native adapter implementation, cross-platform load/no-DLC host tests, observable feature isolation, base-mod still running, and safe rollback. Source passes must never be reported as those outcomes. The provenance correction itself must not be treated as a fix for the separate pink-outline Sims UI issue.
