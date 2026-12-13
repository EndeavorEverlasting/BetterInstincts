# Room census — operator runbook

**Executable owner:** [`betterinstincts/room_census.py`](../betterinstincts/room_census.py) and [`contracts/room-census.v1.json`](../contracts/room-census.v1.json). **State owner:** [`betterinstincts/house_state.py`](../betterinstincts/house_state.py). **Definitions:** [glossary](GLOSSARY.md) / [machine terms](../contracts/glossary.v1.json).

## Offline interface

Read an **existing, explicitly supplied** revisioned lot model; the census does not discover game files or rooms itself.

```sh
python -m scripts.room_census taxonomy
python -m scripts.room_census evaluate --model dist/house-state/<run_id>/<lot>.model.json
```

Build/Buy observations can optionally pass `lot_model` to `build_floor_activity` / `host_listener` for a compact advisory summary. Full item lists remain in the explicit census result. Hypothetical or unknown-provenance entities are excluded and counted as `unverified_claim_count`. Every observed story can be listed; missing coverage is **not** evidence that a floor or room does not exist. No game inputs or save mutations.

**P08 live-game gate:** independently certify exact-patch floor/room geometry, indoor/outdoor boundaries, object presence and style observations on a protected-safe lab session; offline CI cannot close BI-002.

**Prompt routing:** Moonwake **P95 → P124 → P78** (glossary/documentation diet); Trifecta **P08** live proof, **P82** measured offline tests, **P07** integration. See [prompt provenance](PROMPT_INVOCATIONS.md).

## Lowest-basement room/floor/stair correction (2026-12-13)

For visible walls or a dark build grid without a native recognized room/floor, **do not infer an indoor slab, and do not recommend lowering the story**. A basement exterior wall and a pool-facing glass surface have different Build Mode constraints. The read-only, source-tagged [basement recovery diagnostic](BASEMENT_RECOVERY.md) and its [machine contract](../contracts/basement-recovery.v1.json) preserve room enclosure, floor presence, stair landings, existing upper floor and successful pool glass as independent states. The [operator incident](https://github.com/EndeavorEverlasting/BetterInstincts/issues/412) is a regression fixture; actual game certification remains a separate host gate.
