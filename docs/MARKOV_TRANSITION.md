# Markov transition policy

BI-MARKOV-BELLMAN-20261129 extends PS-0245 without replacing its Bellman search, KKT allocator or GP duration comparison. The prior-activity state is a bounded conditional feature alongside the existing needs, inventory, time, funds and prerequisite state, not an assertion that the full game is first-order Markov.

A reviewed producer supplies compact transition counts split chronologically into training and independent holdout. The existing history mechanisms retain raw evidence; this module never scans, stores or replays it. For each previous-activity/chosen-action pair the estimate is (successes + 1)/(successes + failures + 2). The complementary probability leads to absorbing re-observation, not a retry. The existing action probability wins unless sufficient holdout evidence improves Brier loss by at least 0.01. Counts and rows are bounded. Compile once per plan, then look up probabilities in constant time per expansion; no claim of measured end-to-end acceleration.

Supply an optional markov summary to optimize_activity_plan or bellman.markov in the microsystem math packet. Current snapshot must contain the exact capture, actor, household, build, installation profile, state reference and fresh evidence reference. Unique stable markov_action_ref values identify candidate activities; duplicate or unknown references fall back. Failure, hard feasibility, player priority, queue ownership, reserves and execution denial remain unchanged.

The thresholds (12 training, 8 holdout, 0.01 Brier improvement, 256 rows) are initial conservative engineering defaults, not empirically calibrated Sims behavior. The producer and reviewer must authenticate observations, disjoint chronological splits and state semantics; matching references alone do not prove them. No live data producer, native integration or game permission is installed by this policy.

Validation: run python -m unittest discover -s tests -v, the repository's semantic preflight and native-gameplay route checker, then independently challenge the exact candidate before merging. The native MoonWake walker and live certification remain separate from this source work.
