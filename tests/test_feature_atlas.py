import unittest
from datetime import datetime, timezone
from betterinstincts.feature_atlas import fingerprint, qualify_source, classify_merge, project, audit_inventory, protected_paths
from unittest.mock import patch
from scripts import feature_atlas as atlas_cli

S = "a"*40
T = "b"*40
D = "c"*64
E = "d"*64
REF = "local:sha256:"+"e"*64
CANDIDATE = {"sha":S,"test_sha":T,"function_ids":["hunger","rollback"]}
BASE = {"candidate_sha":S,"runtime_id":"linux-ci","route":"FUNCTIONAL_TEST","executed":True,"passed":True,
        "function_ids":["hunger","rollback"],"test_sha":T,"tests":{"executed":2,"passed":2,"failed":0,"skipped":0},"evidence_ref":REF}
REG = {"schema":"betterinstincts.feature-atlas.registry/v1","inventory_complete":False,"features":[
    {"id":"hunger","name":"Hunger","issue":35,"function_ids":["hunger","rollback"]}]}
HOST = {"id":"host-a","platform":"windows","game_capable":True,"native_adapter_verified":True,"game_build":"1.121.342.1030",
        "artifact_sha256":D,"configuration_sha256":E,"applicability":{"hunger":"APPLICABLE"},"evidence_ref":REF}
LIVE = {"feature_id":"hunger","host_id":"host-a","stage":"LIVE_CERTIFIED","source_sha":S,"platform":"windows",
        "game_build":HOST["game_build"],"artifact_sha256":D,"configuration_sha256":E,"observed_at":"2026-12-09T12:00:00Z",
        "original_gameplay_observed":True,"original_runtime_observed":True,"applicable_safety_passed":True,"feature_gate_passed":True,"independent_reviewed":True,"player_save_safety_passed":True,
        "rollback_verified":True,"function_ids":["hunger","rollback"],"evidence_ref":REF}
PROVIDER = {"candidate_sha":S,"current_main_sha":T,"evidence_ref":REF,"open_nondraft":True,"mergeable":True,"scope_owned":True,
            "provider_requirements_passed":True,"applicable_safety_passed":True,"no_hold":True,"no_changes_requested":True,"no_executed_failure":True,
            "changed_paths":["tests/test_example.py"],"effect_scope":"ROUTINE_NON_EFFECT_SOURCE","review":"INDEPENDENT_APPROVED","review_head_sha":S,
            "isolated_tests_verified":True}
POLICY = {"evidence_ref":REF,"main_sha":T,"routine_merge_grant":True,"deferred_review_enabled":True}


def trust(*rows):
    return frozenset(fingerprint(r) for r in rows)


def qualify(*rows, verified=None):
    return qualify_source(CANDIDATE,list(rows),verified if verified is not None else trust(*rows),{"linux-ci","host-a"})


def view(hosts, observations, verified=None, revision=S, source=None):
    payload={"schema":"betterinstincts.feature-atlas.input/v1","hosts":hosts,"observations":observations,
             "feature_revisions":{"hunger":revision},"source_records":{"hunger":source or {}}}
    return project(REG,payload,verified if verified is not None else trust(*hosts,*observations,*([source] if source else [])),
                   now=datetime(2026,12,9,23,tzinfo=timezone.utc))


class AtlasTests(unittest.TestCase):
    def test_one_runtime_suffices(self):
        r=qualify(BASE)
        self.assertEqual(r["status"],"QUALIFIED")
        self.assertFalse(r["platform_quorum_required"])

    def test_partial_scopes_cannot_pool(self):
        self.assertEqual(qualify(dict(BASE,function_ids=["hunger"]),dict(BASE,runtime_id="host-a",function_ids=["rollback"]))["status"],"NOT_QUALIFIED")

    def test_bad_test_counts_and_sha(self):
        for row in (dict(BASE,test_sha=S),dict(BASE,tests=dict(executed=0,passed=0,failed=0,skipped=0)),dict(BASE,tests=dict(executed=2,passed=1,failed=0,skipped=1))):
            self.assertEqual(qualify(row)["status"],"NOT_QUALIFIED")

    def test_reused_url_not_trust(self):
        self.assertEqual(qualify(dict(BASE,runtime_id="host-a"),verified=trust(BASE))["status"],"NOT_QUALIFIED")

    def test_or_routes(self):
        for row in (dict(BASE,route="USER_OPERABILITY",user_success_observed=True),dict(BASE,route="LIFECYCLE_PROOF",lifecycle_completed=True,effect_readback_verified=True)):
            self.assertEqual(qualify(row)["status"],"QUALIFIED")
        self.assertEqual(qualify(dict(BASE,route="LIFECYCLE_PROOF",lifecycle_completed=True))["status"],"NOT_QUALIFIED")

    def test_applicable_failure_veto(self):
        self.assertEqual(qualify(BASE,dict(BASE,runtime_id="host-a",passed=False,tests=dict(executed=2,passed=1,failed=1,skipped=0)))["status"],"FAILED_APPLICABLE_CHECK")

    def test_failed_counts_veto_even_when_top_level_claims_pass(self):
        for flag in (True, None):
            failed = dict(BASE, runtime_id="host-a", passed=flag,
                          tests=dict(executed=2, passed=1, failed=1, skipped=0))
            self.assertEqual(qualify(BASE, failed)["status"], "FAILED_APPLICABLE_CHECK")

    def test_unexecuted_or_wrong_test_does_not_veto(self):
        zero=dict(BASE,passed=False,tests=dict(executed=0,passed=0,failed=0,skipped=0))
        wrong=dict(BASE,passed=False,test_sha=S,tests=dict(executed=2,passed=1,failed=1,skipped=0))
        self.assertEqual(qualify(BASE,zero,wrong)["status"],"QUALIFIED")

    def test_governance_owner_never_deferred(self):
        p=dict(PROVIDER,review="NOT_REVIEWED",changed_paths=["docs/FEATURE_ATLAS.md"])
        r=classify_merge(CANDIDATE,[BASE],p,trust(BASE,p,POLICY),{"linux-ci"},trusted_main_policy=POLICY)
        self.assertEqual(r["status"],"HOLD")
        self.assertTrue(r["protected_scope"])

    def test_independent_merge_and_hold(self):
        s=qualify(BASE)
        result=classify_merge(CANDIDATE,[BASE],PROVIDER,trust(BASE,PROVIDER,POLICY),{"linux-ci"},trusted_main_policy=POLICY)
        self.assertEqual(result["status"],"ELIGIBLE_FOR_TRUSTED_PUBLISHER")
        self.assertFalse(result["executes_merge"])
        hold=dict(PROVIDER,no_hold=False)
        self.assertEqual(classify_merge(CANDIDATE,[BASE],hold,trust(BASE,hold,POLICY),{"linux-ci"},trusted_main_policy=POLICY)["status"],"HOLD")

    def test_review_fallback_not_approval(self):
        p=dict(PROVIDER,review="NOT_REVIEWED")
        self.assertEqual(classify_merge(CANDIDATE,[BASE],p,trust(BASE,p,POLICY),{"linux-ci"},trusted_main_policy=POLICY)["status"],"HOLD")
        debt = dict(kind="INDEPENDENT_REVIEW", status="OUTSTANDING", candidate_sha=S, evidence_ref=REF)
        p=dict(p,outstanding_review_receipt=debt)
        self.assertEqual(classify_merge(CANDIDATE,[BASE],p,trust(BASE,p,POLICY),{"linux-ci"},trusted_main_policy=POLICY)["status"],"HOLD")
        self.assertEqual(classify_merge(CANDIDATE,[BASE],p,trust(BASE,p,POLICY,debt),{"linux-ci"},trusted_main_policy=POLICY)["review"],"REVIEW_DEFERRED_NOT_APPROVED")
        stale=dict(debt,candidate_sha=T)
        q=dict(p,outstanding_review_receipt=stale)
        self.assertEqual(classify_merge(CANDIDATE,[BASE],q,trust(BASE,q,POLICY,stale),{"linux-ci"},trusted_main_policy=POLICY)["status"],"HOLD")
        p=dict(p,changed_paths=["contracts/feature-atlas.v1.json"])
        self.assertEqual(classify_merge(CANDIDATE,[BASE],p,trust(BASE,p,POLICY,debt),{"linux-ci"},trusted_main_policy=POLICY)["status"],"HOLD")

    def test_sensitive_product_owners_are_protected(self):
        for name in ("effect_authority", "control_handoff", "player_presence", "lot_boundary", "host_listener"):
            self.assertTrue(protected_paths(["betterinstincts/" + name + ".py"]))
        self.assertFalse(protected_paths(["betterinstincts/example.py"]))

    def test_save_and_structure_admission_owners_require_task_grant(self):
        # The provider's routine metadata cannot waive existing Sims safety owners.
        protected_owners = (
            "save_policy", "build_library_checkpoint", "screen_admit",
            "queue_supervision", "purchase_dialog", "installed_player_runtime",
            "installation_profiles", "host_automate", "build_integrity",
            "room_census", "compatibility", "modlab",
        )
        for name in protected_owners:
            with self.subTest(owner=name):
                path = "betterinstincts/" + name + ".py"
                self.assertTrue(protected_paths([path]), path)
                provider = dict(PROVIDER, changed_paths=[path],
                                effect_scope="ROUTINE_NON_EFFECT_SOURCE",
                                task_specific_merge_authorized=False)
                outcome = classify_merge(CANDIDATE, [BASE], provider,
                                         trust(BASE, provider, POLICY), {"linux-ci"},
                                         trusted_main_policy=POLICY)
                self.assertEqual(outcome["status"], "HOLD", path)
                self.assertIn("PROTECTED_AUTHORITY", outcome["blockers"], path)
                self.assertTrue(outcome["protected_scope"], path)
                authorized = dict(provider, task_specific_merge_authorized=True)
                qualified = classify_merge(CANDIDATE, [BASE], authorized,
                                           trust(BASE, authorized, POLICY), {"linux-ci"},
                                           trusted_main_policy=POLICY)
                self.assertEqual(qualified["status"],
                                 "ELIGIBLE_FOR_TRUSTED_PUBLISHER", path)
        self.assertFalse(protected_paths(["betterinstincts/example.py"]))

    def test_stale_review_and_main(self):
        p=dict(PROVIDER,review_head_sha=T)
        self.assertEqual(classify_merge(CANDIDATE,[BASE],p,trust(BASE,p,POLICY),{"linux-ci"},trusted_main_policy=POLICY)["status"],"HOLD")
        p=dict(PROVIDER,current_main_sha=S)
        self.assertEqual(classify_merge(CANDIDATE,[BASE],p,trust(BASE,p,POLICY),{"linux-ci"},trusted_main_policy=POLICY)["status"],"HOLD")

    def test_platform_independence(self):
        h2=dict(HOST,id="host-b",platform="mac")
        r=view([HOST,h2],[LIVE])
        self.assertEqual([x["live_certified"] for x in r["coverage"]],[1,0])
        self.assertTrue(r["coverage"][0]["denominator_partial"])

    def test_stale_context_and_unknown_host(self):
        self.assertEqual(view([HOST],[LIVE],revision=T)["coverage"][0]["live_certified"],0)
        self.assertEqual(view([dict(HOST,configuration_sha256=D)],[LIVE])["coverage"][0]["live_certified"],0)
        self.assertEqual(view([HOST],[LIVE],verified=trust(LIVE))["coverage"][0]["unknown"],1)

    def test_no_game_proof_from_linux(self):
        h=dict(HOST,platform="linux",game_capable=False)
        live=dict(LIVE,platform="linux")
        self.assertEqual(view([h],[live])["coverage"][0]["live_certified"],0)

    def test_verified_nontraditional_game_host(self):
        h=dict(HOST,platform="linux-wine")
        live=dict(LIVE,platform="linux-wine")
        self.assertEqual(view([h],[live])["coverage"][0]["live_certified"],1)
        self.assertEqual(view([dict(h,native_adapter_verified=False)],[live])["coverage"][0]["live_certified"],0)

    def test_prior_candidate_cannot_qualify_merge(self):
        p=dict(PROVIDER,candidate_sha=T)
        candidate=dict(CANDIDATE,sha=T)
        result=classify_merge(candidate,[BASE],p,trust(BASE,p,POLICY),{"linux-ci"},trusted_main_policy=POLICY)
        self.assertEqual(result["status"],"HOLD")
        self.assertIn("SOURCE_EVIDENCE",result["blockers"])

    def test_inventory_audit(self):
        reg=dict(REG,features=[dict(REG["features"][0],paths=["betterinstincts/hunger.py"])])
        result=audit_inventory(reg,["betterinstincts/hunger.py","betterinstincts/other.py"])
        self.assertEqual(result["mapped_product_modules"],1)
        self.assertEqual(result["unmapped_product_modules"],["betterinstincts/other.py"])
        self.assertFalse(result["coverage_complete"])

    def test_rollback_required(self):
        self.assertEqual(view([HOST],[dict(LIVE,rollback_verified=False)])["coverage"][0]["live_certified"],0)

    def test_later_failure_supersedes_live_not_source(self):
        bad=dict(LIVE,stage="FAILED",observed_at="2026-12-09T13:00:00Z")
        source={"candidate_sha":S,"state":"MERGED_READBACK","merge_commit_sha":T,"main_readback_verified":True,"evidence_ref":REF}
        r=view([HOST],[LIVE,bad],source=source)
        self.assertEqual(r["coverage"][0]["live_certified"],0)
        self.assertEqual(r["features"][0]["source_state"],"MERGED_READBACK")

    def test_unverified_or_stale_adverse_cannot_restore_certification(self):
        bad=dict(LIVE,stage="FAILED",observed_at="2026-12-09T13:00:00Z")
        untrusted=dict(bad,observed_at="2026-12-09T14:00:00Z")
        stale=dict(bad,observed_at="2026-12-09T15:00:00Z",source_sha=T)
        for newer, verified in ((untrusted, trust(HOST,LIVE,bad)), (stale, trust(HOST,LIVE,bad,stale))):
            r=view([HOST],[LIVE,bad,newer],verified=verified)
            self.assertEqual(r["coverage"][0]["live_certified"],0)
            self.assertEqual(r["features"][0]["hosts"][0]["stages"]["LIVE_CERTIFIED"],"SUPERSEDED_BY_FAILED")
        repaired=dict(LIVE,observed_at="2026-12-09T16:00:00Z")
        self.assertEqual(view([HOST],[LIVE,bad,repaired])["coverage"][0]["live_certified"],1)

    def test_audit_ignores_inherited_git_location(self):
        with patch.dict("os.environ", {"GIT_DIR": "/bad", "GIT_WORK_TREE": "/bad", "GIT_INDEX_FILE": "/bad", "GIT_COMMON_DIR": "/bad", "ATLAS_KEEP": "yes"}), patch.object(atlas_cli, "read", return_value=REG), patch.object(atlas_cli.subprocess, "check_output", return_value="betterinstincts/hunger.py\0") as call:
            self.assertEqual(atlas_cli.main(["--audit-repo"]),0)
            env=call.call_args.kwargs["env"]
            self.assertEqual(env["ATLAS_KEEP"],"yes")
            self.assertFalse(any(k in env for k in ("GIT_DIR","GIT_WORK_TREE","GIT_INDEX_FILE","GIT_COMMON_DIR")))

    def test_projection_recomputes_source_eligibility(self):
        data={"schema":"betterinstincts.feature-atlas.input/v1","hosts":[],"observations":[],
              "feature_revisions":{"hunger":S},"source_assessments":{"hunger":{
                  "candidate":CANDIDATE,"eligible_runtime_ids":["linux-ci"],"receipts":[BASE],
                  "provider":PROVIDER,"trusted_main_policy":POLICY}}}
        row=project(REG,data,trust(BASE,PROVIDER,POLICY))["features"][0]
        self.assertEqual(row["source_qualification"]["status"],"QUALIFIED")
        self.assertEqual(row["merge_admission"]["status"],"ELIGIBLE_FOR_TRUSTED_PUBLISHER")
        self.assertEqual(row["source_state"],"UNVERIFIED")
        self.assertEqual(row["hosts"],[])

    def test_no_evidence_no_coverage(self):
        r=view([],[])
        self.assertEqual(r["coverage"],[])
        self.assertFalse(r["inventory_complete"])


if __name__ == "__main__":
    unittest.main()
