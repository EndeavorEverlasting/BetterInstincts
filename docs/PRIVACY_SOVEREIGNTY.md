# Operator privacy sovereignty — source/publication boundary

**Rule:** reusable source may be public; individual operator facts are local. contracts/installation-profiles.v1.json owns settings shape; Windows LOCALAPPDATA/BetterInstincts and Linux XDG settings store individual values. Never mirror preferences, personal decisions, identifiers, credentials, behavior traces, game saves, household identities, raw captures or host paths to Git, GitHub issues, PRs, CI artifacts, community packages or model exports.

## Claude/BIP certification walker

1. Read AGENTS.md and its existing ontology, doctrine, agent rules and live-cert owners, this policy and consultation BI-OPERATOR-PRIVACY-SOVEREIGNTY-20261211. Preserve human control, protected saves, operator OFF and independent native game acceptance.
2. Classify outbound data as PUBLIC_GENERIC (source, contracts and synthetic fixtures), PRIVATE_LOCAL (operator identity/preferences/behavior/session), or REVIEWED_SANITIZED (purpose-limited semantic aggregate with no individual values). Unknown means PRIVATE_LOCAL. Publish only genuinely generic or independently reviewed sanitized data.
3. Open Claude Code in the repository root; confirm project .claude/settings.json is loaded and the PreToolUse hook fires. Demonstrate denial of a synthetic .env write and permission of a safe dummy source write; never use real credentials.
4. Install Git hooks on each checkout with: git config --local core.hooksPath .githooks. Ensure .githooks/pre-commit and .githooks/pre-push are executable (on Unix: chmod +x .githooks/pre-*). Verify git config --local --get core.hooksPath reports .githooks. They are not installed merely by merging source. Never use --no-verify, force-push or disable guards.
5. Run python -m unittest tests.test_privacy_guard -v; python -m scripts.privacy_guard tracked; and python -m scripts.privacy_guard staged before live certification. Pre-commit scans staged blobs; pre-push inspects each outgoing commit, including personal values added then removed in a later commit. PRIVACY_GUARD_DENY:<code> means STOP and prints no source values.
6. Use safe synthetic denied/allowed canaries on the actual Claude host; record hook state separately from source CI. Only afterward advance native BIP gameplay certification through accepted game/save/scene/input and user OFF gates.
7. Review every GitHub API output (PR/issue/comment/title/artifact), log and learning export for user-derived free text. Local Git hooks cannot intercept direct GitHub APIs. Public receipt uses generic codes, counts and nonidentifying synthetic labels only.

## Remote model input is also an export boundary

Claude Code tools may relay file content to an external model. Never directly load the OS-local preference/profile files, operator-specific learning state, raw gameplay captures or private agent transcripts into model context. Use local-only deterministic evaluators and disclose only nonidentifying, purpose-limited projections. A project hook supplements, but does not replace, native OS access controls and cross-harness restrictions. Unknown classifications fail closed.

## Proof ceiling, limits and recovery

.gitignore does not untrack earlier commits. Remote CI runs after upload, so is a backstop. High-confidence regex/path screening cannot reliably detect all personal preferences, names, user-derived behavioral values or image content; operator-data classification remains mandatory after a green scan. A clean branch cannot prove historical cleanliness. Claude project settings do not certify hook activation on Windows. Other harnesses and direct GitHub/API/cloud tools require their own admission gates. Nothing enables automatic telemetry or model upload.

On detecting a leak, stop publication, preserve forensic context privately, do not echo material into an issue, and follow credential rotation and authorized history remediation as applicable. A later delete does not remove earlier published Git objects.

## Deterministic Eighth Gear agent tooling

Companion source tools and public-safe receipt schema live in `contracts/privacy-certification.v1.json` and `scripts/privacy_certification.py`, with Claude skill `.claude/skills/privacy-certification/SKILL.md`. See `docs/PRIVACY_TOOLING.md` for commands, exact source-vs-host proof, CI commit-history admission and Feature Atlas ownership. This is an extension of this policy, not a second local profile owner.
