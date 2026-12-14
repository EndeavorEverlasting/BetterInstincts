## Career event choices are not Work Hard tones

The Work Hard policy below remains the owner for rabbit-hole shift tones and attention handoff. **Career-event/chance-card decisions** are different, modal, recipient-specific choices and are now exposed through `career_service.evaluate_career_event_turn` and `contracts/career-decisions.v1.json`, with details in [CAREER_DECISIONS.md](CAREER_DECISIONS.md). A risky event may require weighing possible performance, pay, skill, mood and relationships; don't blindly choose a visible option or infer Yes/No IDs from the Work panel. Source-only choices have no game-effect permit; an installed game-native response hook and separate P08 observation remain required.

# Career performance budgeting (horizon BI-006 lane)

Teen **High School Student** daily homework routing lives under [`docs/TEEN_HOMEWORK.md`](TEEN_HOMEWORK.md) and `contracts/teen-homework.v1.json`.

**Async peer microsystem:** [`docs/CAREER_SERVICE.md`](CAREER_SERVICE.md) / `contracts/career-service.v1.json` keeps a sticky `CAREER_OBLIGATION` in tandem with need services so agents do not forget homework while recovering needs. Policy lanes still delegate to `teen_homework` / `school_day`.

That lane budgets the career-panel **homework** daily task for teens at home (lot-scan → put in inventory when the book is on a surface, then inventory/computer recovery, survival ordering). It is **BI-006-adjacent** career-performance scaffolding only — not adult employment promotion proof and not scenario **Get a career** (`docs/SCENARIO_GOALS.md`).

Proof ceiling remains offline host catalog + supplied observations until game-certified career progression evidence exists under horizon gates.

## Deterministic Work Hard → next-Sim attention

The source-only career port `career_service.evaluate_work_shift_tone` inspects one **current-capture** work shift for the **selected** household member, without replacing the teen homework microsystem. The policy is for confirmed `AT_WORK` **rabbit-hole** shifts, including qualifying part-time jobs, not an active-career appointment or a Sim still walking to work.

**Promotion opportunity:** An observed `promotion_requirements: MET`, `daily_task: COMPLETE` or `NOT_REQUIRED`, `performance: BELOW_TARGET`, and a truly available `WORK_HARD` tone create a candidate. The selected member must also clear the existing household's mood, temperament and personal-needs welfare floor, have an observed `NORMAL` tone owned by the game/host (not the player), and have an unreserved queue. The recommendation does **not** guarantee promotion or guess a performance gain. Unknown data, player-set tones, exhaustion, completed performance, missing prerequisites or unavailable options do not produce Work Hard.

**Sequence:** observed at work → `WORK_HARD_ADMISSION_REQUIRED` (advisory only) → independent exact-patch native effect admission → **fresh observation** of `current_tone: WORK_HARD` → existing household next-awake portrait handoff → fresh newly selected Sim/needs/queue assessment. A work tone that should not be changed simply releases attention to an eligible awake peer; an active career does **not** auto-release because that would abandon playable career duties. No portrait movement without a verified roster, and no arbitrary second scheduler.

The host exposes `CAREER_WORK_HARD_ADMISSION_REQUIRED` before `AWAKE_HOUSEHOLD_HANDOFF_READY` while preserving global player, scene, save, camera and overlay gates. Both plans have `execute_allowed: false`. `contracts/career-service.v1.json#work_shift_tone` and `contracts/household-economy.v1.json#work_shift` own the machine vocabulary; `tests/test_career_service.py` and `tests/test_household_economy.py` cover adversity. The coverage registry lists `career-work-hard-tone` as **SOURCE_PRESENT, NOT GAME_CERTIFIED**. Exact EA-native action and P08 Windows validation remain issue #171; BI-002 hunger remains active.

**External mechanic grounding (not native API proof):** [EA careers guide](https://help.ea.com/en/articles/the-sims/the-sims-4/the-sims-4-careers/) discusses promotion requirements, daily tasks and mood; the [Prima Sims 4 gameplay guide](https://primagames.com/eguides/the-sims-4-eguide/get-a-job/going-work) discusses choosing work tones from an at-work Sim portrait. Neither provides version-pinned EA script/tuning IDs or installs the feature.

## Native shift reconciliation

Issue #389 is a native responder gap. The operator report and screenshots establish the symptom. They leave the current Sim's attendance, queued interaction, rabbit-hole membership and leave status unverified.

### Installed script trace

Static inspection of installed Windows build **1.121.361.1020**, embedded Python **3.7**. These are SHA-256 fingerprints of individual archive members and authored descriptions of their lifecycle. Pack directories were present, but enabled-pack precedence and the selected career's effective tuning remain unverified.

| Script member | SHA-256 |
| --- | --- |
| careers/career_base.pyc | 9c007e65ef4b0f69d52b30f3dec09e80a4aa0148133d73c57ac027570eae8071 |
| careers/career_tracker.pyc | 7fb5660c4b232e36803af590d4c230edbc5817bdca8dce6de885f3350ab8b1eb |
| careers/career_service.pyc | 279e0049c33684ed61f541a4a700dbdc4d110fda935af9375ab9e8ed7825e449 |
| rabbit_hole/career_rabbit_hole.pyc | 509ef797e954ebe67145184ba9f85ecf52ce276205839354d8c7b8fb27047444 |
| server_commands/career_commands.pyc | e501c3383bbec9b157c120de00f4cdaddb653f5ee9b84c5983db0206ab0e165f |
| services/rabbit_hole_service.pyc | 1560ae4048e783ff02658289519aa6420e0eedb9514a7c430195b2dbf8093b34 |

1. CareerBase._start_work_callback(self, scheduler, alarm_data, extra_data) short-circuits on attendance already set. Its ordinary path starts a career session and creates end and, where eligible, late alarms. Leave, events and work from home have distinct branches. CareerBase.create_work_state_msg(self) projects the career state for the HUD, including time off, attendance and lateness.
2. The live command careers.send_to_work resolves the Sim and career through the tracker. Its handler send_to_work(sim_id: int = None, career_uid: int = None, _connection=None) checks early work and availability, then calls CareerBase.put_sim_in_career_rabbit_hole(self). CareerTracker.available_for_work(self, career) can allow the same career when attendance is set. A retained rabbit-hole ID can separately stop dispatch before the service call. The command discards the rabbit-hole submit result.
3. RabbitHoleService queues the tuned affordance for a local instantiated Sim and listens for its start. The travel path has its own traveling phase and finishing callback. CareerRabbitHole.on_activate(self) enters CareerBase.attend_work(self, interaction=None, start_tones=True). First attendance can increment worked days, change PTO, start tones, cancel the late alarm and emit WorkdayStart. The service can apply tuned begin loot even if attendance has already been counted.
4. CareerBase._end_work_callback(self, _) branches to CareerBase.leave_work(self, left_early=False) for attendance. Normal removal clears applicable interaction and away state and can advance linked or subsequent entries. Career reward processing uses work duration accumulated by tones. An active cancellation can settle wages and affect linked Sims. Work-session cleanup also clears shift state and alarms, so invoking it as a reset risks changing legitimate career consequences.
5. CareerBase.on_inactive_rabbit_hole_canceled(self) clears just the stored ID on the inactive cancellation path. That is a candidate only for an orphan reference with verified no prior attendance. EA career service restoration also has a precedent for re-entering an attended ordinary career when its ID is missing. The service-wide restore scans and can settle unrelated Sims. A per-Sim re-entry requires effective tuning and a live check of begin loot, alarm and tone continuity first.

### Current gate

The career service and an opt-in host-listener helper have a bounded read-only assessment for supplied evidence. The two classifications distinguish attendance contradiction from an inactive orphan reference. Capture references, a shared game-state revision and freshness are shape checks. Authenticating the producer, current process, live game scene and disposable save remains the native host gate.

Reuse the existing response port pattern for a future on-game-thread recheck, attempt reservation and independent readback. No native cleanup is admitted until the reproduced case identifies the exact failed transition and demonstrates a single ordinary wage settlement. The mechanics registry records source coverage. Feature Atlas has its own inventory in #359 and host admission in #360. The effect, installation, shadow parity, host certification and cutover gates remain open. Issues #371 and #376 retain listener and installed-source ownership.
