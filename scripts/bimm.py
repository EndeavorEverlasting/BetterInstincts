"""BIMM local CLI/GUI. All mod mutations are explicit; no background agents."""
import argparse
import json

from betterinstincts.bimm import BIMM, BIMMError, publisher_sources, github_repository_releases


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mods-root")
    parser.add_argument("--library-root")
    parser.add_argument("--game-build")
    parser.add_argument("--platform", choices=["windows", "mac"], default="windows")
    parser.add_argument("--pack", action="append", default=[])
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("sources")
    capabilities = sub.add_parser("capabilities", help="Read-only optional DLC status; never blocks the base game")
    capabilities.add_argument("--feature", action="append", default=[], help="feature_id=EP01,GP02; omit packs for base-only")
    capabilities.add_argument("--confirm-no-packs", action="store_true", help="Explicitly attest zero enabled packs; omission means UNKNOWN")
    refresh_plan = sub.add_parser("refresh-plan", help="Read-only custom-content loading/restart guidance; never closes the game")
    refresh_plan.add_argument("--kind", help="Known kind (TRAY_LOT, TRAY_ROOM, PACKAGE_CC, SCRIPT_MOD, etc.)")
    refresh_plan.add_argument("--asset-name", help="Filename-only hint; a ZIP is not automatically classified")
    refresh_plan.add_argument("--import-complete", action="store_true", help="Caller-reported complete import")
    refresh_plan.add_argument("--game-running", choices=("yes", "no", "unknown"), default="unknown")
    refresh_plan.add_argument("--visible", choices=("yes", "no", "unknown"), default="unknown")
    refresh_plan.add_argument("--main-menu-retry", action="store_true")
    refresh_plan.add_argument("--full-process-restart-attempted", action="store_true")
    refresh_plan.add_argument("--save-state", default="UNKNOWN",
                              choices=("UNKNOWN", "UNSAVED", "SAVING", "FAILED", "PERSISTED_CURRENT"))
    refresh_plan.add_argument("--save-revision-verified", action="store_true")
    refresh_plan.add_argument("--idle-ms", type=int)
    refresh_plan.add_argument("--operator-not-busy", action="store_true")
    refresh_plan.add_argument("--restart-opt-in", action="store_true")
    refresh_plan.add_argument("--process-verified", action="store_true")
    refresh_plan.add_argument("--scene-safe", action="store_true")
    refresh_plan.add_argument("--desktop-uncontended", action="store_true")
    refresh_plan.add_argument("--effects-settled", action="store_true")
    sub.add_parser("map")
    health = sub.add_parser("health", help="Read-only local Mod Health assessment")
    health.add_argument("--external-report", help="Explicit normalized local advice JSON (never uploaded)")
    health.add_argument("--max-files", type=int, default=10_000)
    repos = sub.add_parser("repos")
    repos.add_argument("--mod-id", required=True)
    sub.add_parser("gui")
    sub.add_parser("status")
    sub.add_parser("releases")
    sub.add_parser("preset-list", help="List explicitly saved local BIMM mod cohorts")
    saved = sub.add_parser("preset-save", help="Save immutable current BIMM-owned cohort")
    saved.add_argument("--name", required=True)
    viewed = sub.add_parser("preset-preview", help="Read-only compare with named preset")
    viewed.add_argument("--name", required=True)
    restored = sub.add_parser("preset-restore", help="Restore via existing guarded cohort transaction")
    restored.add_argument("--name", required=True)
    restored.add_argument("--game-stopped", action="store_true")
    graph = sub.add_parser("graph", help="Read-only dependency graph and cohort impact")
    graph.add_argument("--select", action="append", default=[], help="mod_id=version or mod_id=REMOVE")
    migrate = sub.add_parser("migrate", help="Read-only exact-build patch migration preview")
    migrate.add_argument("--target-build", required=True)
    migrate.add_argument("--target-pack", action="append", default=None)
    imp = sub.add_parser("import")
    imp.add_argument("--mod-id", required=True)
    imp.add_argument("--version", required=True)
    imp.add_argument("--file", action="append", required=True)
    imp.add_argument("--supports-build", action="append", default=[])
    imp.add_argument("--requires-pack", action="append", default=[])
    install = sub.add_parser("install")
    install.add_argument("--mod-id", required=True)
    install.add_argument("--version", required=True)
    install.add_argument("--game-stopped", action="store_true")
    install.add_argument("--ack-unknown", action="store_true")
    uninst = sub.add_parser("uninstall")
    uninst.add_argument("--mod-id", required=True)
    uninst.add_argument("--game-stopped", action="store_true")
    preview = sub.add_parser("preview")
    preview.add_argument("--mod-id", required=True)
    preview.add_argument("--version")
    preview.add_argument("--ack-unknown", action="store_true")
    cohort = sub.add_parser("profile")
    cohort.add_argument("--select", action="append", required=True, help="mod_id=version; mod_id=REMOVE to uninstall")
    cohort.add_argument("--apply", action="store_true")
    cohort.add_argument("--game-stopped", action="store_true")
    cohort.add_argument("--ack-unknown", action="store_true")
    pin = sub.add_parser("pin")
    pin.add_argument("--mod-id", required=True)
    pin.add_argument("--version", required=True)
    enable = sub.add_parser("auto")
    enable.add_argument("choice", choices=["on", "off"])
    reconcile = sub.add_parser("reconcile")
    reconcile.add_argument("--game-stopped", action="store_true")
    recovery = sub.add_parser("recover")
    recovery.add_argument("--game-stopped", action="store_true")
    args = parser.parse_args(argv)
    if args.command == "refresh-plan":
        from betterinstincts.bimm_content_refresh import (
            assess_refresh, infer_content_kind, KNOWN_KINDS
        )
        def tri(value):
            return {"yes": True, "no": False, "unknown": None}[value]
        try:
            if not args.kind and not args.asset_name:
                raise ValueError("CONTENT_KIND_OR_ASSET_NAME_REQUIRED")
            kind = args.kind or infer_content_kind(args.asset_name)["kind"]
            if kind not in KNOWN_KINDS:
                raise ValueError("UNKNOWN_CONTENT_KIND")
            report = assess_refresh(
                content_kind=kind,
                import_complete=True if args.import_complete else None,
                game_running=tri(args.game_running),
                content_visible=tri(args.visible),
                main_menu_retry=args.main_menu_retry,
                full_process_restart_attempted=args.full_process_restart_attempted,
                save_state=args.save_state,
                current_save_revision_verified=args.save_revision_verified,
                idle_ms=args.idle_ms,
                operator_busy=False if args.operator_not_busy else None,
                restart_opt_in=args.restart_opt_in,
                process_identity_verified=args.process_verified,
                scene_safe=args.scene_safe,
                desktop_owner_available=args.desktop_uncontended,
                effects_reconciled=args.effects_settled,
            )
            print(json.dumps(report, indent=2))
            return 0
        except ValueError as exc:
            print(json.dumps({"state": "INVALID_INPUT", "code": str(exc),
                              "execute_allowed": False}))
            return 2
    if args.command == "capabilities":
        from betterinstincts.pack_capabilities import evaluate_capabilities, PackCapabilityError
        try:
            if args.confirm_no_packs and args.pack:
                raise PackCapabilityError("CONFLICTING_EMPTY_AND_REPORTED_PACKS")
            requirements = {"core": []}
            for entry in args.feature:
                if "=" not in entry:
                    raise PackCapabilityError("INVALID_FEATURE_REQUIREMENT")
                name, csv = entry.split("=", 1)
                if name in requirements:
                    raise PackCapabilityError("DUPLICATE_FEATURE_ID")
                requirements[name] = csv.split(",") if csv else []
            known = [] if args.confirm_no_packs else (args.pack if args.pack else None)
            report = evaluate_capabilities(
                requirements, known,
                source="PLAYER_REPORTED" if known is not None else "UNOBSERVED",
            )
            print(json.dumps(report, indent=2))
            return 0
        except PackCapabilityError as exc:
            print(json.dumps({"status": "INVALID_INPUT", "code": str(exc)}))
            return 2
    if args.command == "map":
        from betterinstincts.modlab import inspect_mods_root
        if not args.mods_root:
            parser.error("map requires the selected --mods-root.")
        try:
            result = inspect_mods_root(args.mods_root)
            print(json.dumps(result, indent=2))
            return 0
        except (ValueError, OSError) as exc:
            print(json.dumps({"status": "BLOCKED", "code": str(exc)}))
            return 2
    if args.command == "sources":
        print(json.dumps({"sources": publisher_sources()}, indent=2))
        return 0
    if args.command == "repos":
        try:
            print(json.dumps(github_repository_releases(args.mod_id), indent=2))
            return 0
        except (BIMMError, OSError) as exc:
            print(json.dumps({"status": "BLOCKED", "code": str(exc)}))
            return 2
    if args.command == "gui":
        from betterinstincts.bimm_ui import launch
        launch(mods_root=args.mods_root, library_root=args.library_root,
               game_build=args.game_build, platform=args.platform)
        return 0
    if not args.mods_root or not args.library_root or not args.game_build:
        parser.error("For mod operations specify --mods-root, --library-root and --game-build.")
    try:
        manager = BIMM(args.mods_root, args.library_root, args.game_build,
                       args.platform, args.pack)
        if args.command == "health":
            from betterinstincts.bimm_health import inspect_health
            result = inspect_health(manager, external_report=args.external_report,
                                    max_files=args.max_files)
        elif args.command == "preset-list":
            from betterinstincts.bimm_presets import list_presets
            result = {"presets": list_presets(manager), "gameplay_certified": False}
        elif args.command == "preset-save":
            from betterinstincts.bimm_presets import create_preset
            result = create_preset(manager, args.name)
        elif args.command == "preset-preview":
            from betterinstincts.bimm_presets import preview_preset
            result = preview_preset(manager, args.name)
        elif args.command == "preset-restore":
            from betterinstincts.bimm_presets import restore_preset
            result = restore_preset(manager, args.name, game_stopped=args.game_stopped)
        elif args.command == "graph":
            from betterinstincts.bimm_planner import dependency_graph
            chosen = {}
            for selector in args.select:
                if "=" not in selector:
                    raise BIMMError("INVALID_GRAPH_SELECTOR")
                mod_id, release = selector.split("=", 1)
                if not release or mod_id in chosen:
                    raise BIMMError("DUPLICATE_OR_EMPTY_GRAPH_SELECTOR")
                chosen[mod_id] = None if release == "REMOVE" else release
            result = dependency_graph(manager, selections=chosen)
        elif args.command == "migrate":
            from betterinstincts.bimm_planner import patch_migration
            result = patch_migration(manager, target_build=args.target_build,
                                     target_packs=args.target_pack)
        elif args.command == "status":
            result = {"state": manager._state(), "gameplay_certified": False}
        elif args.command == "releases":
            result = {"releases": manager.list_releases()}
        elif args.command == "import":
            result = manager.import_release(args.mod_id, args.version, args.file,
                                            builds=args.supports_build,
                                            packs=args.requires_pack)
        elif args.command == "install":
            result = manager.install(args.mod_id, args.version,
                                     game_stopped=args.game_stopped,
                                     allow_unknown=args.ack_unknown)
        elif args.command == "uninstall":
            result = manager.uninstall(args.mod_id, game_stopped=args.game_stopped)
        elif args.command == "preview":
            result = manager.preview(args.mod_id, args.version,
                                     allow_unknown=args.ack_unknown)
        elif args.command == "profile":
            choices = {}
            for selector in args.select:
                if "=" not in selector:
                    raise BIMMError("INVALID_PROFILE_SELECTOR")
                mod_id, release = selector.split("=", 1)
                if mod_id in choices or not release:
                    raise BIMMError("DUPLICATE_OR_EMPTY_SELECTOR")
                choices[mod_id] = None if release == "REMOVE" else release
            result = (manager.apply_profile(choices, game_stopped=args.game_stopped,
                                            allow_unknown=args.ack_unknown) if args.apply
                      else manager.plan_profile(choices, allow_unknown=args.ack_unknown))
        elif args.command == "pin":
            result = manager.pin(args.mod_id, args.version)
        elif args.command == "auto":
            result = manager.set_auto(args.choice == "on")
        elif args.command == "reconcile":
            result = manager.reconcile(game_stopped=args.game_stopped)
        else:
            result = manager.recover(game_stopped=args.game_stopped)
    except (BIMMError, OSError, KeyError, TypeError, ValueError) as exc:
        print(json.dumps({"status": "BLOCKED", "code": str(exc)}))
        return 2
    print(json.dumps(result, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
