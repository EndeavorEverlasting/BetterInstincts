"""Synthetic regression suite for three read-only recording decision models (#430).

Never accesses ChatGPT history, Windows desktop/game files or real video frames.
"""
from __future__ import annotations

from copy import deepcopy
from hashlib import sha256
import contextlib
from io import StringIO
import json
from pathlib import Path
import tempfile
import unittest

from betterinstincts.recording_training_bridge import (
    _sha, generated_code_sha256, inspect_recording, render_advisory_policy,
    terminal_gate, training_packet,
)
from betterinstincts.recording_decision_models import (
    RecordingDecisionError, analyze_decision_sequences, coalesce_decision_reports,
    decision_terminal_gate,
)
from scripts.chatgpt_recording_bridge import main as cli_main


class RecordingDecisionModelsTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.video = self.root / "operator-upload.mp4"
        self.video.write_bytes(b"\x00\x00\x00\x18ftypisom" + b"synthetic")
        self.inspection = inspect_recording(
            self.video, consent_ref="consent-430", origin_ref="upload-430")
        self.annotations = self.make_annotations()

    def make_annotations(self):
        # Choose complete independent *trials* with 4 train and 2 holdout
        # in each of two observed paths, using the bridge's exact partition.
        video_sha = self.inspection["recording_sha256"]
        routes = []
        for route in ("slow", "direct"):
            chosen = {"train": [], "holdout": []}
            for i in range(2000):
                tid = f"{route}-trial-{i:04d}"
                bucket = int(sha256((video_sha + ":trial:" + tid)
                                    .encode("ascii")).hexdigest(), 16) % 5
                stage = "holdout" if bucket == 0 else "train"
                if len(chosen[stage]) < (2 if stage == "holdout" else 4):
                    chosen[stage].append(tid)
                if len(chosen["train"]) == 4 and len(chosen["holdout"]) == 2:
                    break
            self.assertEqual(len(chosen["train"]), 4)
            self.assertEqual(len(chosen["holdout"]), 2)
            routes.extend((route, tid) for tid in chosen["train"] + chosen["holdout"])
        episodes = []
        clock = 0
        for route, tid in routes:
            actions = ["OPEN_MENU", "OPEN_SKILLS"] if route == "slow" else ["OPEN_SKILLS"]
            for i, action in enumerate(actions):
                eid = f"episode-{len(episodes):03d}"
                elapsed = 6500 if action == "OPEN_MENU" else 600
                before, after = "before-" + eid, "after-" + eid
                terminal = i == len(actions) - 1
                episodes.append({
                    "id": eid, "trial_id": tid, "start_ms": clock,
                    "end_ms": clock + elapsed, "before_ref": before,
                    "after_ref": after, "scene": "LIVE", "event": action,
                    "outcome": "PANEL_VISIBLE" if terminal else "MENU_OPEN",
                    "reviewed": True, "review_ref": "review-" + eid,
                    "player_interrupted": False,
                    "decision": {
                        "goal_id": "SHOW_SKILLS", "context_id": "LIVE_MODE",
                        "route_id": route, "start_state": "PANEL_CLOSED",
                        "step_status": "SUCCESS",
                        "goal_status": "MET" if terminal else "IN_PROGRESS",
                        "goal_evidence_ref": after if terminal else None,
                        "player_directed": False, "risk_units": 0,
                        "resource_cost_units": 0,
                    }
                })
                clock += elapsed + 100
        return {
            "schema": "betterinstincts.recording-annotations/v1",
            "recording_sha256": video_sha, "episodes": episodes,
        }

    def packet(self, annotations=None):
        return training_packet(
            self.inspection, annotations if annotations is not None else self.annotations,
            platform="chatgpt-python", exact_game_build="PATCH-EXACT-430")

    def analyze(self, annotations=None, packet=None):
        sidecar = annotations if annotations is not None else self.annotations
        return analyze_decision_sequences(packet if packet is not None else self.packet(sidecar),
                                          sidecar)

    def test_trial_partition_keeps_every_step_in_only_one_set(self):
        p = self.packet()
        groups = {}
        for group in ("train", "holdout"):
            for row in p[group]:
                self.assertEqual(groups.setdefault(row["trial_id"], group), group)
        self.assertEqual(len(groups), 12)
        self.assertEqual(sum(tid.startswith("slow") for tid in groups), 6)
        self.assertEqual(len(p["train"]) + len(p["holdout"]), len(self.annotations["episodes"]))

    def test_backward_compatible_legacy_episode_partition(self):
        s = deepcopy(self.annotations)
        for row in s["episodes"]:
            del row["trial_id"]
        p = self.packet(s)
        self.assertTrue(all("trial_id" not in r for r in p["train"] + p["holdout"]))
        self.assertIn("def propose", render_advisory_policy(p))
        with self.assertRaisesRegex(RecordingDecisionError, "TRIAL_ID"):
            analyze_decision_sequences(p, s)

    def test_whole_trial_excluded_on_one_unreviewed_step(self):
        s = deepcopy(self.annotations)
        s["episodes"][0]["reviewed"] = False
        p = self.packet(s)
        self.assertEqual(sum(x["reason"] == "TRIAL_NOT_FULLY_REVIEWED" for x in p["excluded"]), 2)
        self.assertFalse(any(x["trial_id"] == s["episodes"][0]["trial_id"]
                             for x in p["train"] + p["holdout"]))
        r = self.analyze(s, p)
        self.assertEqual(r["sequence_model"]["excluded_episode_count"], 2)
        self.assertTrue(any("REVIEW_REQUIRED" in x["signals"]
                            for x in r["moment_model"]["signals"]))

    def test_player_takeover_excludes_entire_trial_and_highlights_it(self):
        s = deepcopy(self.annotations)
        s["episodes"][0]["player_interrupted"] = True
        p = self.packet(s)
        self.assertEqual(sum(x["reason"] == "TRIAL_NOT_FULLY_REVIEWED" for x in p["excluded"]), 2)
        r = self.analyze(s, p)
        self.assertTrue(any("PLAYER_INTERRUPTION" in x["signals"]
                            for x in r["moment_model"]["signals"]))
        self.assertNotIn(s["episodes"][0]["trial_id"],
                         [t["trial_id"] for t in r["sequence_model"]["trials"]])

    def test_moments_are_timestamped_and_source_bound(self):
        r = self.analyze()
        signals = r["moment_model"]["signals"]
        self.assertTrue(any("LONG_ACTION_WINDOW" in x["signals"] for x in signals))
        self.assertTrue(any("GOAL_CONFIRMED_IN_ANNOTATION" in x["signals"] for x in signals))
        for x in signals:
            self.assertLess(x["start_ms"], x["end_ms"])
            self.assertIn("before_ref", x)
        self.assertEqual(r["recording_sha256"], self.inspection["recording_sha256"])
        self.assertEqual(r["reviewed_annotation_sha256"], _sha(self.annotations))
        self.assertFalse(r["execute_allowed"])
        self.assertIsNone(r["control_permit"])

    def test_sequence_effectiveness_computes_goals_and_costs(self):
        r = self.analyze()
        trials = r["sequence_model"]["trials"]
        self.assertEqual(len(trials), 12)
        self.assertTrue(all(t["goal_status"] == "MET" for t in trials))
        self.assertTrue(all(t["eligible_for_path_comparison"] for t in trials))
        slow = [t for t in trials if t["route_id"] == "slow"]
        direct = [t for t in trials if t["route_id"] == "direct"]
        self.assertTrue(all(t["duration_ms"] > 7000 for t in slow))
        self.assertTrue(all(t["duration_ms"] == 600 for t in direct))
        self.assertTrue(all(t["action_count"] == 2 for t in slow))
        self.assertTrue(all(t["action_count"] == 1 for t in direct))

    def test_path_frontier_prefers_observed_non_dominated_direct_route(self):
        r = self.analyze()
        paths = {p["route_id"]: p for p in r["path_model"]["observed_paths"]}
        self.assertEqual(set(paths), {"slow", "direct"})
        self.assertEqual(paths["direct"]["status"], "PARETO_CANDIDATE_HOLDOUT_MEASURED")
        self.assertEqual(paths["slow"]["status"], "TRAINING_PARETO_DOMINATED")
        self.assertEqual(paths["slow"]["dominated_by"], ["direct"])
        self.assertEqual(paths["direct"]["observed_action_path"], ["OPEN_SKILLS"])
        self.assertEqual(r["path_model"]["frontier"], ["direct"])
        self.assertFalse(r["path_model"]["causal_optimality_proven"])

    def test_path_compare_never_crosses_different_goal_or_start_context(self):
        s = deepcopy(self.annotations)
        for row in s["episodes"]:
            if row["decision"]["route_id"] == "direct":
                row["decision"]["start_state"] = "PANEL_ALREADY_OPEN"
        r = self.analyze(s)
        paths = {p["route_id"]: p for p in r["path_model"]["observed_paths"]}
        self.assertEqual(paths["slow"]["dominated_by"], [])
        self.assertTrue(paths["slow"]["status"].startswith("PARETO_CANDIDATE"))

    def test_holdout_changes_do_not_select_or_rank_train_paths(self):
        baseline = self.analyze()
        s = deepcopy(self.annotations)
        held = {r["id"] for r in self.packet()["holdout"]}
        for row in s["episodes"]:
            if row["id"] in held:
                row["decision"]["goal_status"] = (
                    "NOT_MET" if row["decision"]["goal_status"] == "MET"
                    else row["decision"]["goal_status"])
        changed = self.analyze(s)
        original_paths = {x["route_id"]: x for x in baseline["path_model"]["observed_paths"]}
        changed_paths = {x["route_id"]: x for x in changed["path_model"]["observed_paths"]}
        for route in original_paths:
            self.assertEqual(original_paths[route]["training"],
                             changed_paths[route]["training"])
            self.assertEqual(original_paths[route]["dominated_by"],
                             changed_paths[route]["dominated_by"])

    def test_unknown_goal_cannot_enter_path_optimization(self):
        s = deepcopy(self.annotations)
        for row in s["episodes"]:
            if row["decision"]["route_id"] == "direct" and row["decision"]["goal_status"] == "MET":
                row["decision"]["goal_status"] = "UNKNOWN"
                row["decision"]["goal_evidence_ref"] = None
        r = self.analyze(s)
        self.assertNotIn("direct", [x["route_id"] for x in r["path_model"]["observed_paths"]])
        self.assertTrue(any(t["goal_status"] == "UNKNOWN" for t in r["sequence_model"]["trials"]))

    def test_player_directed_path_is_descriptive_only(self):
        s = deepcopy(self.annotations)
        for row in s["episodes"]:
            if row["decision"]["route_id"] == "direct":
                row["decision"]["player_directed"] = True
        r = self.analyze(s)
        self.assertTrue(any("PLAYER_DIRECTION_PROTECTED" in x["signals"]
                            for x in r["moment_model"]["signals"]))
        self.assertFalse(any(t["eligible_for_path_comparison"] for t in
                             r["sequence_model"]["trials"] if t["route_id"] == "direct"))
        self.assertNotIn("direct", [x["route_id"] for x in r["path_model"]["observed_paths"]])

    def test_high_risk_route_cannot_be_optimization_candidate(self):
        s = deepcopy(self.annotations)
        for row in s["episodes"]:
            if row["decision"]["route_id"] == "direct":
                row["decision"]["risk_units"] = 3
        r = self.analyze(s)
        self.assertNotIn("direct", [x["route_id"] for x in r["path_model"]["observed_paths"]])

    def test_terminal_goal_evidence_is_mandatory(self):
        s = deepcopy(self.annotations)
        terminal = next(x for x in s["episodes"] if x["decision"]["goal_status"] == "MET")
        terminal["decision"]["goal_evidence_ref"] = "different-frame"
        with self.assertRaisesRegex(RecordingDecisionError, "FINAL_GOAL_EVIDENCE"):
            self.analyze(s)
        s = deepcopy(self.annotations)
        terminal = next(x for x in s["episodes"] if x["decision"]["goal_status"] == "MET")
        del terminal["decision"]["goal_evidence_ref"]
        with self.assertRaisesRegex(RecordingDecisionError, "FINAL_GOAL_EVIDENCE"):
            self.analyze(s)

    def test_preterminal_goal_or_inconsistent_trial_context_denied(self):
        s = deepcopy(self.annotations)
        s["episodes"][0]["decision"]["goal_status"] = "MET"
        with self.assertRaisesRegex(RecordingDecisionError, "PREMATURE_GOAL"):
            self.analyze(s)
        s = deepcopy(self.annotations)
        s["episodes"][1]["decision"]["goal_id"] = "OTHER_GOAL"
        with self.assertRaisesRegex(RecordingDecisionError, "TRIAL_CONTEXT_DRIFT"):
            self.analyze(s)

    def test_reused_frame_and_unaccounted_evidence_denied(self):
        s = deepcopy(self.annotations)
        s["episodes"][1]["before_ref"] = s["episodes"][0]["after_ref"]
        with self.assertRaisesRegex(ValueError, "EVIDENCE_REUSED"):
            self.packet(s)
        p = self.packet()
        s = deepcopy(self.annotations)
        s["episodes"][0]["event"] = "SOMETHING_ELSE"
        with self.assertRaisesRegex(RecordingDecisionError, "PACKET_EPISODE_SOURCE_DRIFT"):
            self.analyze(s, p)

    def test_tampered_or_repartitioned_packet_denied(self):
        p = self.packet()
        p["train"][0]["event"] = "INJECTED"
        with self.assertRaisesRegex(RecordingDecisionError, "DIGEST"):
            self.analyze(packet=p)
        p = self.packet()
        tid = p["train"][0]["trial_id"]
        moved = [x for x in p["train"] if x["trial_id"] == tid]
        p["train"] = [x for x in p["train"] if x["trial_id"] != tid]
        p["holdout"].extend(moved)
        p["packet_sha256"] = _sha({k: v for k, v in p.items() if k != "packet_sha256"})
        with self.assertRaisesRegex(RecordingDecisionError, "PARTITION_ASSIGNMENT"):
            self.analyze(packet=p)

    def test_no_unobserved_route_synthesis_or_actuation(self):
        r = self.analyze()
        source_paths = {tuple(t["action_path"]) for t in r["sequence_model"]["trials"]}
        self.assertTrue(all(tuple(p["observed_action_path"]) in source_paths
                            for p in r["path_model"]["observed_paths"]))
        self.assertFalse(r["path_model"]["counterfactual_search_allowed"])
        self.assertFalse(r["execute_allowed"])

    def test_independent_provider_readback_required_for_decision_terminal(self):
        packet = self.packet()
        report = self.analyze(packet=packet)
        commit = "a" * 40
        claimed = {
            "receipt_id": "provider-430", "platform": packet["platform"],
            "recording_sha256": packet["recording_sha256"],
            "packet_sha256": packet["packet_sha256"],
            "generated_code_sha256": generated_code_sha256(packet),
            "exact_game_build": packet["exact_game_build"],
            "source_commit": commit, "effect_class": "READ_ONLY",
            "observed_status": "REVIEWED_EVIDENCE_STAGED",
            "decision_report_sha256": report["report_sha256"],
        }
        self.assertEqual(decision_terminal_gate(packet, report, claimed, None,
                                                source_commit=commit)["state"], "HOLD")
        bad = dict(claimed, decision_report_sha256="f" * 64)
        self.assertEqual(decision_terminal_gate(packet, report, bad, lambda _: claimed,
                                                source_commit=commit)["state"], "HOLD")
        provider = dict(claimed, provider_receipt_id="trans-430",
                        readback_method="AUTHENTICATED_PROVIDER_LOOKUP")
        provider["decision_report_sha256"] = "f" * 64
        self.assertEqual(decision_terminal_gate(packet, report, claimed, lambda _: provider,
                                                source_commit=commit)["state"], "HOLD")
        provider["decision_report_sha256"] = report["report_sha256"]
        verified = decision_terminal_gate(packet, report, claimed, lambda _: provider,
                                          source_commit=commit)
        self.assertEqual(verified["state"], "PASS_PROVIDER_DECISION_REPORT_ONLY")
        self.assertFalse(verified["gameplay_certified"])
        self.assertIsNone(verified["control_permit"])
        report["moment_model"]["signals"].append({"injected": True})
        self.assertEqual(decision_terminal_gate(packet, report, claimed, lambda _: provider,
                                                source_commit=commit)["state"], "HOLD")

    def test_cli_analyze_returns_bounded_advisory_report_without_writes(self):
        p = self.root / "reviewed.json"
        p.write_text(json.dumps(self.annotations), encoding="utf-8")
        out = StringIO()
        with contextlib.redirect_stdout(out):
            code = cli_main([
                "analyze", "--recording", str(self.video), "--sidecar", str(p),
                "--source", "LOCAL_OPERATOR_FILE", "--consent-ref", "consent-430",
                "--origin-ref", "upload-430", "--exact-game-build", "PATCH-EXACT-430",
            ])
        self.assertEqual(code, 0)
        result = json.loads(out.getvalue())
        self.assertEqual(result["state"], "OFFLINE_RECORDING_DECISION_CANDIDATE")
        self.assertEqual(result["decision_report"]["schema"],
                         "betterinstincts.recording-decision-report/v1")
        self.assertNotIn("gameplay_certified\": true", out.getvalue())
        self.assertEqual({p.name for p in self.root.iterdir()},
                         {"operator-upload.mp4", "reviewed.json"})


    def test_holdout_only_route_never_leaks_into_candidate_discovery(self):
        s = deepcopy(self.annotations)
        holdout_ids = {x["id"] for x in self.packet()["holdout"]}
        target = next(row for row in s["episodes"]
                      if row["id"] in holdout_ids and row["decision"]["route_id"] == "direct")
        target["decision"]["route_id"] = "holdout_secret"
        r = self.analyze(s)
        self.assertNotIn("holdout_secret",
                         [p["route_id"] for p in r["path_model"]["observed_paths"]])
        self.assertNotIn("holdout_secret", r["path_model"]["frontier"])

    def second_report(self):
        other = self.root / "other-explicit.mp4"
        other.write_bytes(self.video.read_bytes() + b"-distinct")
        other_inspected = inspect_recording(other, consent_ref="consent-431", origin_ref="upload-431")
        s = deepcopy(self.annotations)
        s["recording_sha256"] = other_inspected["recording_sha256"]
        p = training_packet(other_inspected, s, platform="chatgpt-python",
                            exact_game_build="PATCH-EXACT-430")
        return analyze_decision_sequences(p, s)

    def test_multiple_recordings_coalesce_without_file_or_game_input(self):
        first = self.analyze()
        other = self.second_report()
        combined = coalesce_decision_reports([other, first])
        self.assertEqual(combined["schema"], "betterinstincts.recording-decision-batch/v1")
        self.assertEqual(len(combined["sources"]), 2)
        self.assertEqual(combined["trial_count"], 24)
        self.assertTrue(combined["all_sources_require_independent_provider_readback"])
        self.assertFalse(combined["execute_allowed"])
        self.assertFalse(combined["causal_optimality_proven"])
        self.assertEqual(combined, coalesce_decision_reports([first, other]))
        self.assertEqual({p["route_id"] for p in combined["observed_paths"]},
                         {"direct", "slow"})

    def test_duplicate_or_tampered_source_reports_cannot_coalesce(self):
        report = self.analyze()
        with self.assertRaisesRegex(RecordingDecisionError, "DUPLICATE_SOURCE"):
            coalesce_decision_reports([report, report])
        with self.assertRaisesRegex(RecordingDecisionError, "REPORT_BATCH_BOUND"):
            coalesce_decision_reports([])
        changed = deepcopy(report)
        changed["sequence_model"]["trials"][0]["route_id"] = "invented"
        with self.assertRaisesRegex(RecordingDecisionError, "DIGEST"):
            coalesce_decision_reports([changed])

    def test_coalescence_rejects_unrelated_platform_and_game_build(self):
        first = self.analyze()
        other = self.second_report()
        other["platform"] = "windows-powershell"
        other["report_sha256"] = _sha({k: v for k, v in other.items() if k != "report_sha256"})
        with self.assertRaisesRegex(RecordingDecisionError, "PLATFORM_OR_BUILD_MISMATCH"):
            coalesce_decision_reports([first, other])
        other = self.second_report()
        other["exact_game_build"] = "OTHER-PATCH"
        other["report_sha256"] = _sha({k: v for k, v in other.items() if k != "report_sha256"})
        with self.assertRaisesRegex(RecordingDecisionError, "PLATFORM_OR_BUILD_MISMATCH"):
            coalesce_decision_reports([first, other])


    def test_cli_coalesce_only_explicit_reports_and_no_output_files(self):
        first = self.root / "report-one.json"
        second = self.root / "report-two.json"
        first.write_text(json.dumps(self.analyze()), encoding="utf-8")
        second.write_text(json.dumps(self.second_report()), encoding="utf-8")
        before = {p.name for p in self.root.iterdir()}
        output = StringIO()
        with contextlib.redirect_stdout(output):
            code = cli_main(["coalesce", "--report", str(first), "--report", str(second)])
        self.assertEqual(code, 0)
        payload = json.loads(output.getvalue())
        self.assertEqual(payload["trial_count"], 24)
        self.assertGreater(payload["moment_counts"].get("LONG_ACTION_WINDOW", 0), 0)
        self.assertFalse(payload["execute_allowed"])
        self.assertEqual(before, {p.name for p in self.root.iterdir()})

    def test_cli_coalesce_denies_missing_explicit_reports(self):
        out = StringIO()
        with contextlib.redirect_stdout(out):
            code = cli_main(["coalesce"])
        self.assertEqual(code, 2)
        self.assertEqual(json.loads(out.getvalue())["state"], "HOLD")


    def test_all_excluded_clip_retains_review_needed_moment_diagnostics(self):
        sidecar = deepcopy(self.annotations)
        for row in sidecar["episodes"]:
            row["reviewed"] = False
        packet = training_packet(self.inspection, sidecar,
                                 platform="chatgpt-python",
                                 exact_game_build="PATCH-EXACT-430",
                                 allow_no_reviewed=True)
        self.assertEqual(packet["training_stage"], "REVIEW_REQUIRED_NO_REVIEWED_EPISODES")
        self.assertFalse(packet["train"])
        self.assertFalse(packet["holdout"])
        report = analyze_decision_sequences(packet, sidecar)
        self.assertEqual(report["sequence_model"]["reviewed_trial_count"], 0)
        self.assertEqual(report["path_model"]["frontier"], [])
        self.assertTrue(any("REVIEW_REQUIRED" in m["signals"]
                            for m in report["moment_model"]["signals"]))
        self.assertEqual(terminal_gate(packet, {}, lambda _: {}, source_commit="a" * 40)["state"],
                         "HOLD")

    def test_cli_all_excluded_analyze_review_only_prepare_still_denies(self):
        sidecar = deepcopy(self.annotations)
        for row in sidecar["episodes"]:
            row["player_interrupted"] = True
        path = self.root / "all-interrupted.json"
        path.write_text(json.dumps(sidecar), encoding="utf-8")
        params = ["--recording", str(self.video), "--sidecar", str(path),
                  "--consent-ref", "consent-430", "--origin-ref", "upload-430",
                  "--exact-game-build", "PATCH-EXACT-430"]
        output = StringIO()
        with contextlib.redirect_stdout(output):
            code = cli_main(["analyze", *params])
        self.assertEqual(code, 0)
        payload = json.loads(output.getvalue())
        self.assertEqual(payload["state"], "REVIEW_REQUIRED_NO_TRAINING")
        self.assertEqual(payload["decision_report"]["path_model"]["observed_paths"], [])
        self.assertTrue(all("PLAYER_INTERRUPTION" in x["signals"]
                            for x in payload["decision_report"]["moment_model"]["signals"]))
        output = StringIO()
        with contextlib.redirect_stdout(output):
            code = cli_main(["prepare", *params])
        self.assertEqual(code, 2)
        self.assertIn("NO_REVIEWED_EXAMPLES", output.getvalue())

    def test_coalesce_accepts_unmodified_canonical_analyze_envelopes(self):
        self.second_report()  # stages a distinct, explicitly selected video
        second_video = self.root / "other-explicit.mp4"
        second_annotations = deepcopy(self.annotations)
        second_annotations["recording_sha256"] = sha256(second_video.read_bytes()).hexdigest()
        cases = [
            ("first", self.video, self.annotations, "consent-430", "upload-430"),
            ("second", second_video, second_annotations, "consent-431", "upload-431"),
        ]
        report_paths = []
        for label, clip, sidecar, consent, origin in cases:
            evidence_file = self.root / (label + "-review.json")
            evidence_file.write_text(json.dumps(sidecar), encoding="utf-8")
            capture = StringIO()
            with contextlib.redirect_stdout(capture):
                code = cli_main(["analyze", "--recording", str(clip),
                                 "--sidecar", str(evidence_file),
                                 "--source", "LOCAL_OPERATOR_FILE",
                                 "--consent-ref", consent, "--origin-ref", origin,
                                 "--exact-game-build", "PATCH-EXACT-430"])
            self.assertEqual(code, 0)
            payload = json.loads(capture.getvalue())
            self.assertEqual(payload["state"], "OFFLINE_RECORDING_DECISION_CANDIDATE")
            report_file = self.root / (label + "-canonical-output.json")
            report_file.write_text(capture.getvalue(), encoding="utf-8")
            report_paths.extend(["--report", str(report_file)])
        combined = StringIO()
        with contextlib.redirect_stdout(combined):
            self.assertEqual(cli_main(["coalesce", *report_paths]), 0)
        self.assertEqual(json.loads(combined.getvalue())["trial_count"], 24)

        # The outer envelope must be internally coherent, not an arbitrary
        # report substitution wrapped in a claimed "analyze" state.
        tampered = json.loads((self.root / "first-canonical-output.json").read_text())
        tampered["generated_code_sha256"] = "f" * 64
        invalid = self.root / "invalid-canonical.json"
        invalid.write_text(json.dumps(tampered), encoding="utf-8")
        out = StringIO()
        with contextlib.redirect_stdout(out):
            self.assertEqual(cli_main(["coalesce", "--report", str(invalid)]), 2)
        self.assertIn("CANONICAL_ANALYZE_ENVELOPE_MISMATCH", out.getvalue())

    def test_duplicate_trial_replay_does_not_inflate_pareto_support(self):
        report = self.analyze()
        report["sequence_model"]["trials"].append(deepcopy(report["sequence_model"]["trials"][0]))
        report["report_sha256"] = _sha({k: v for k, v in report.items()
                                        if k != "report_sha256"})
        with self.assertRaisesRegex(RecordingDecisionError, "BATCH_DUPLICATE_TRIAL_ID"):
            coalesce_decision_reports([report])


if __name__ == "__main__":
    unittest.main()
