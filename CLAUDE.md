# Claude Code — BetterInstincts entrypoint

Read `AGENTS.md` and every mandatory owner it routes to. For every BIP/build/certification/agent walker, additionally load `docs/PRIVACY_SOVEREIGNTY.md` and `contracts/privacy-sovereignty.v1.json`.

Operator-specific decisions, preferences, credentials, identifiers, behavior traces, raw game observations, captures, sessions and personal values stay in the existing OS-local operator profile. Never send raw operator-private values into Claude model context, delegated agents or external tools, nor copy them to tracked Git, PR/issue text, CI outputs or community/model exports. Use locally computed, reviewed nonidentifying projections only. Repository examples must be synthetic. Unknown data classifications fail closed. Before any publication run `python -m scripts.privacy_guard tracked`, then staged/outgoing checks, and verify the local Git hooks are active. Do not bypass them. Safe generalized code and contracts may be published following repository governance and independent review.

GitHub source cannot certify that Claude project hooks have loaded on the operator's Windows host: verify project settings and demonstrate both synthetic denied and permitted tool actions before BIP live certification. Existing player-first, save, OS, consent and OFF protections still apply. Report SOURCE / HOST / GAMEPLAY independently.
## Deterministic BIP privacy certification tools

Before BIP certification or public Git publication, load `.claude/skills/privacy-certification/SKILL.md` and run `python -m scripts.privacy_certification preflight`, followed by `doctor`, `canary`, `benchmark`, and `publication` when diagnosing or measuring failures. Use `receipt` for typed public proof. These source canaries are not evidence of the Windows Claude hook or live gameplay.
