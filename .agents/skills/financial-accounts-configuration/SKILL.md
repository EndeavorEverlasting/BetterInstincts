---
name: financial-accounts-configuration
description: Set up SimRealist SNBank accounts and direct-deposit splits for a Sims 4 household. Covers checking, savings, retirement, business, career and loan accounts, for the whole household or chosen members. Use for /financial-accounts-configuration or requests to arrange, extend or verify Sims' bank accounts.
---

# Financial accounts configuration

Plan each Sim's SNBank accounts, apply the plan in the game, then compare what the game shows with the plan. Run commands from the repository root.

## 1. Collect the household

Build a profile from what the operator says or what is visible in the game. Ask only for facts that change the plan. Pass it on stdin, or save it outside the repository; never commit household or Sim names.

```json
{
  "schema": "betterinstincts.household-profile/v1",
  "household_name": "HOUSEHOLD",
  "home": "LOT",
  "world": "WORLD",
  "members": [
    {"key": "sim-1", "name": "FIRST LAST", "aliases": [], "life_stage": "elder", "employment": "retired", "groups": ["grandparents"]},
    {"key": "sim-2", "name": "FIRST LAST", "life_stage": "adult", "employment": "employed", "groups": ["parents"]},
    {"key": "sim-3", "name": "FIRST LAST", "life_stage": "teen", "employment": "student"}
  ]
}
```

List every household member, including those who will not be changed, so the plan can name who to leave alone. Use `aliases` for earlier surnames.

## 2. Choose the targets

The default is everyone. When the operator names a subset, pass it with `--only`; use `--except` to leave people out. Both repeat, and accept a key, a full or first name, a group, a life stage or an employment value. If a word is ambiguous, prefix it: `group:parents`, `name:...`.

```sh
python -m scripts.financial_accounts_configuration plan --household FILE
python -m scripts.financial_accounts_configuration plan --household FILE --only grandparents
python -m scripts.financial_accounts_configuration plan --household FILE --except teen
```

If a selector is rejected, ask who was meant. Do not rerun for the whole household.

## 3. Choose the arrangement

With no other instruction, each Sim gets the preset that fits their role:

| Preset | Applies to | Accounts | Shared funds |
| --- | --- | --- | --- |
| `retiree` | retired | checking 40%, savings 35% | 25% |
| `working_adult` | employed or self-employed | savings 25% | 75% |
| `teen_saver` | teens | "Future Fund" savings 100%, §1,000 opening deposit, §200 weekly | 0% |

A Sim with no matching preset is held; ask what they should have. `--preset NAME` uses one preset for every target. For anything else, pass `--arrangements FILE` with a list like this:

```json
[{"only": ["sim-2"],
  "accounts": [{"type": "savings", "percent": 20}, {"type": "retirement", "percent": 10}],
  "household_percent": 70,
  "income": "eligible career income"}]
```

Account types are `checking`, `savings`, `retirement`, `business`, `career` and `loan`. Optional account fields are `name`, `opening_deposit`, `weekly_contribution`, `debit_card` and `bill_payments`. Splits must total 100. A loan needs an `amount` the operator chose; never suggest one to fill a gap.

## 4. Apply the plan

The command prints a brief and sends nothing to the game. Check `docs/HUMAN_FIRST_HARNESS.md` and `contracts/effect-authority.v1.json` before any game input.

- No native SNBank adapter exists. The operator can follow the brief in SNBank's phone app, or an agent can apply it through the repository's admitted, player-first game controls. Record agent actions as `.agents/skills/native-responder-recovery/SKILL.md` describes.
- Look at existing accounts first, and reuse a match.
- Confirm the features the brief lists as unconfirmed. SNBank's public pages do not mention retirement or business accounts, pensions, age rules or renaming, and described recurring transfers as a future feature.
- If a feature is missing, leave it out and report it. Do not change a Sim's job, retirement status or age, and do not use money cheats.

## 5. Verify and report

Reopen each account and record what the game shows, keyed by member. Then run `check` with the same targeting and arrangement options used for the plan:

```json
{"sim-1": {
  "accounts": {
    "checking": {"owners": ["sim-1"], "percent": 40, "balance": 20},
    "savings": {"owners": ["sim-1"], "percent": 35, "balance": 20}},
  "household_percent": 25,
  "unsupported": {"pension_income": "No pension category in the installed version"}}}
```

```sh
python -m scripts.financial_accounts_configuration check --household FILE --observed FILE
```

Include any planned name, opening deposit, weekly contribution, debit card or bill setting in the account's values. Never fill in a value you did not see; a missing value is reported as a mismatch.

Report each Sim's accounts, owner, balances, percentages, money moved, unsupported features and anything still held. Say whether the values came from the game or only from the plan.
