# Gym replacement and unit-outline recovery — live operator handoff (2026-12-13)

## Parent outcome: PLACE THE BETTER LOT FIRST

The player is replacing **Movers & Shakers**, a **30x20** Gym lot, with **gibbi point gym & pool**, creator **create4sims**, Gallery export held in their private OpenAI Library as `create4sims_Blueprint_gibbi point gym  pool.zip`. The lot's `.trayitem` was inspected (not inferred from a screenshot): its encoded dimensions are **30x20**. **It fits the existing lot exactly; no new world or lot is needed.**

Immediate player-directed steps in the game:
1. Preserve the current lot in **My Library** as a rollback point (the player already did so during outline recovery; verify it remains available, don't overwrite it).
2. Open Gallery > **My Library** and choose `gibbi point gym & pool`; verify **30x20**, then **Place Lot** onto Movers & Shakers and select **Replace Lot** with furnished placement as desired.
3. After placement, inspect pool, entrances/stairs and routing. Leave venue type **Gym** if the player wants the ordinary community gym for now. Avoid silent recreation, lot swaps or purchases by automated agents.
4. When ready for the arcade/pool ownership phase, register a **Small Business** in Live Mode and use a **Small Business Venue** purchase/assignment route, rather than assuming the ordinary Gym venue is directly owned. The household can live in a different world. Plan entry fee, arcade activities and safety/access design after placement.

## Verified observations and truth limits

- **USER_OBSERVED:** bright magenta/red room or unit boundaries were visible in Build Mode. The keyboard shortcut and claimed toolbar control were unavailable/ineffective in this session.
- **USER_OBSERVED RECOVERY:** replacing the same lot with its own saved **My Library** copy cleared those lines immediately, **without restarting** The Sims 4. Later screenshot shows normal non-red selection handles on outdoor construction.
- **FILE_INSPECTED:** ZIP 223,688 bytes with `.trayitem`, `.blueprint`, and `.bpi` artifacts; lot title `gibbi point gym & pool`; maker `create4sims`; encoded width/height 30/20.
- **PUBLIC DOCUMENTATION:** EA's *How to set up a Small Business in The Sims 4 Businesses & Hobbies* documents Small Business registration and separate Business Venue lots; source https://help.ea.com/en/articles/the-sims/the-sims-4/how-to-set-up-a-small-business/.
- **UNKNOWN:** root trigger for the lines, whether saving/re-import regenerates stale unit metadata, and which game patch or mod interactions are involved. Don't turn the recovery into a proven root-cause diagnosis.
- **NOT DONE:** Agent did not operate the live Sims client, inspect the user's saved game, install mods or certify the replacement building in-game.

## Backlog: investigate visual overlay independently of today's placement

Reproduce on a disposable, operator-attested game session and selected lot only, using before/after screenshots, exact patch, venue type, unit-outline state and Library-save/replace sequence. Separate visible room boundary overlays from red invalid-placement indicators. Capture attempts with O/control absent, no restart, a Library round-trip recovery and a negative case if round-trip fails. No save editing, no hidden GUI effect, no assumptions about optional pack absence.

## Governance and ownership

Keep this a **docs-only continuation**. The user-facing Sims assistance must not ask pack-ownership questions when the observed issue can be diagnosed without them; this is already tracked in [BIMM #405](https://github.com/EndeavorEverlasting/BetterInstincts/issues/405) and [PR #406](https://github.com/EndeavorEverlasting/BetterInstincts/pull/406). Defer pack auto-detection and mod compatibility to the existing BIMM owner; do not spin up another mod manager.

Relevant rules: [AGENTS.md](../../AGENTS.md), [Build Library checkpoint](../BUILD_LIBRARY_CHECKPOINT.md), [BI-002](../../plans/active/BI-002.md). This handoff must not supersede BI-002's hunger cert or existing user-save protections.

## Status
- CHANGED: consultation and handoff proposed in a branch (no gameplay code changes).
- PROVED: exact replacement dimensions from privately supplied tray ZIP; matching old lot screenshot; operator recovery observation.
- NEXT: player places the matching 30x20 lot; later optional managed-business conversion. Host-specific red-line causality remains untested.
