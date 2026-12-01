"""Negative and positive startup recovery checks. No game or screen access."""
import unittest

from scripts.startup_recovery import assess, load_contract, inspect_source_dependencies


class StartupRecoveryTests(unittest.TestCase):
    def state(self, operation, **facts):
        out = assess(operation, **facts)
        self.assertIsNone(out["control_permit"])
        self.assertEqual(out["proof_ceiling"], "POLICY_ONLY_NOT_GAME_EFFECT")
        return out["state"]

    def test_contract_declares_separate_optional_dependencies(self):
        cfg = load_contract()
        self.assertFalse(cfg["operations"]["dismiss_memory_boost"]["pyautogui_required"])
        self.assertTrue(cfg["operations"]["load_authorized_dev_save"]["pyautogui_required_for_template_path"])

    def test_current_source_proves_operation_specific_adapter_claim(self):
        evidence = inspect_source_dependencies()
        self.assertTrue(evidence["template_navigation_imports_pyautogui"])
        self.assertTrue(evidence["memory_blocker_imports_win32_click"])
        self.assertFalse(evidence["memory_blocker_imports_pyautogui"])

    def test_memory_boost_does_not_require_pyautogui(self):
        self.assertEqual(self.state("dismiss_memory_boost", modal_present=True,
                                   modal_known=True, target_fresh=True,
                                   win32_available=True, host_admitted=True),
                         "READY_FOR_GUARDED_HOST_DISPATCH")

    def test_stale_coordinates_invalidate_the_target_even_with_adapter(self):
        self.assertEqual(self.state("dismiss_memory_boost", modal_present=True,
                                   modal_known=True, win32_available=True,
                                   host_admitted=True), "RECOVER_FRESH_MODAL_TARGET")

    def test_unknown_modal_is_not_auto_dismissed(self):
        self.assertEqual(self.state("dismiss_memory_boost", modal_present=True,
                                   target_fresh=True, win32_available=True,
                                   host_admitted=True), "OPERATOR_DECISION_REQUIRED")

    def test_unobserved_modal_is_not_mistaken_for_absent(self):
        self.assertEqual(self.state("dismiss_memory_boost"), "RECOVER_MODAL_OBSERVATION")

    def test_absent_modal_cannot_receive_a_click(self):
        self.assertEqual(self.state("dismiss_memory_boost", modal_present=False,
                                   target_fresh=True, win32_available=True,
                                   host_admitted=True), "ALREADY_CLEAR")

    def test_win32_route_missing_adapter_is_a_recovery_gate(self):
        self.assertEqual(self.state("dismiss_memory_boost", modal_present=True,
                                   modal_known=True, target_fresh=True,
                                   win32_available=False,
                                   host_admitted=True), "RECOVER_WIN32_ADAPTER")
        self.assertEqual(self.state("dismiss_memory_boost", modal_present=True,
                                   modal_known=True, target_fresh=True,
                                   host_admitted=True), "INSPECT_WIN32_ADAPTER")

    def test_save_provenance_outranks_every_adapter(self):
        self.assertEqual(self.state("load_authorized_dev_save",
                                   pyautogui_available=True, target_fresh=True,
                                   host_admitted=True), "DENY_PROTECTED_OR_UNATTESTED_SAVE")

    def test_template_navigation_missing_pyautogui_is_operation_specific(self):
        self.assertEqual(self.state("load_authorized_dev_save", save_authorized=True,
                                   pyautogui_available=False,
                                   target_fresh=True, host_admitted=True),
                         "RECOVER_TEMPLATE_ADAPTER")
        self.assertEqual(self.state("load_authorized_dev_save", save_authorized=True),
                         "INSPECT_TEMPLATE_ADAPTER")

    def test_verified_alternate_is_not_automatic_game_permission(self):
        self.assertEqual(self.state("load_authorized_dev_save", save_authorized=True,
                                   alternate_navigator_verified=True, target_fresh=True,
                                   host_admitted=True), "VERIFY_ALTERNATE_NAVIGATOR")

    def test_pyautogui_navigation_requires_current_target(self):
        self.assertEqual(self.state("load_authorized_dev_save", save_authorized=True,
                                   pyautogui_available=True, host_admitted=True),
                         "RECOVER_FRESH_SAVE_TARGET")

    def test_no_lease_means_no_effect(self):
        self.assertEqual(self.state("dismiss_memory_boost", modal_present=True,
                                   modal_known=True, target_fresh=True,
                                   win32_available=True), "HOST_ADMISSION_REQUIRED")

    def test_player_presence_and_unknown_outcome_preempt_work(self):
        self.assertEqual(self.state("dismiss_memory_boost", modal_present=True,
                                   modal_known=True, target_fresh=True,
                                   win32_available=True, host_admitted=True,
                                   human_active=True), "YIELD_TO_PLAYER")
        self.assertEqual(self.state("dismiss_memory_boost", modal_present=True,
                                   modal_known=True, target_fresh=True,
                                   win32_available=True, host_admitted=True,
                                   unresolved_effect=True), "RECONCILE_EFFECT_FIRST")

    def test_unknown_operation_rejected(self):
        with self.assertRaises(ValueError):
            assess("delete_save")


if __name__ == "__main__":
    unittest.main()
