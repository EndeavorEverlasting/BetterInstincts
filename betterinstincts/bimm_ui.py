"""Desktop BIMM: explicit opt-in player controls. Tkinter, stdlib, no hidden watcher."""
from __future__ import annotations

import json
import webbrowser

from betterinstincts.bimm import BIMM, BIMMError, publisher_sources


def launch(*, mods_root=None, library_root=None, game_build=None, platform="windows"):
    import tkinter as tk
    from tkinter import filedialog, messagebox, simpledialog, ttk

    window = tk.Tk()
    window.title("BetterInstincts Mod Manager · BIMM")
    window.geometry("1030x740")
    window.minsize(800, 570)

    mods = tk.StringVar(value=mods_root or "")
    library = tk.StringVar(value=library_root or "")
    build = tk.StringVar(value=game_build or "")
    platform_var = tk.StringVar(value=platform)
    version = tk.StringVar(value="")
    enabled_packs = tk.StringVar(value="")
    status = tk.StringVar(value="Select an explicit Mods folder and a separate library; no files changed.")
    sources = publisher_sources()

    shell = ttk.Frame(window, padding=16)
    shell.pack(fill="both", expand=True)
    ttk.Label(shell, text="BetterInstincts · Mod Manager", font=("Segoe UI", 19, "bold")).pack(anchor="w")
    ttk.Label(shell, text="Exact-build releases · Reversible changes · Player-controlled installs").pack(anchor="w", pady=(0, 12))

    paths = ttk.Frame(shell)
    paths.pack(fill="x")

    def choose_path(var):
        selected = filedialog.askdirectory(title="Select explicit folder")
        if selected:
            var.set(selected)

    ttk.Label(paths, text="Sims Mods").grid(row=0, column=0, sticky="w")
    ttk.Entry(paths, textvariable=mods).grid(row=0, column=1, sticky="ew", padx=8, pady=3)
    ttk.Button(paths, text="Browse", command=lambda: choose_path(mods)).grid(row=0, column=2)
    ttk.Label(paths, text="BIMM library").grid(row=1, column=0, sticky="w")
    ttk.Entry(paths, textvariable=library).grid(row=1, column=1, sticky="ew", padx=8, pady=3)
    ttk.Button(paths, text="Browse", command=lambda: choose_path(library)).grid(row=1, column=2)
    ttk.Label(paths, text="Exact game build").grid(row=2, column=0, sticky="w")
    ttk.Entry(paths, textvariable=build, width=24).grid(row=2, column=1, sticky="w", padx=8, pady=3)
    ttk.Combobox(paths, textvariable=platform_var, values=("windows", "mac"), state="readonly", width=11).grid(row=2, column=2)
    ttk.Label(paths, text="Enabled pack IDs").grid(row=3, column=0, sticky="w")
    ttk.Entry(paths, textvariable=enabled_packs).grid(row=3, column=1, sticky="ew", padx=8, pady=3)
    ttk.Label(paths, text="User-reported, comma-separated", width=30).grid(row=3, column=2, sticky="w")
    paths.columnconfigure(1, weight=1)

    ttk.Label(shell, text="Catalog & installed releases", font=("Segoe UI", 12, "bold")).pack(anchor="w", pady=(14, 4))
    table = ttk.Treeview(shell, columns=("creator", "kind", "evidence", "installed"), show="headings", height=12)
    for col, label, width in (
        ("creator", "Publisher", 170), ("kind", "Mod / purpose", 310),
        ("evidence", "Release evidence", 190), ("installed", "Installed", 110)):
        table.heading(col, text=label)
        table.column(col, width=width, stretch=True)
    table.pack(fill="both", expand=True)
    details = tk.Text(shell, height=5, wrap="word")
    details.pack(fill="x", pady=(7, 4))
    details.insert("1.0", "Select a catalog entry to view its publisher link and local releases.\n"
                            "Source listings alone do not establish compatible downloadable versions.")
    details.configure(state="disabled")

    controls = ttk.Frame(shell)
    controls.pack(fill="x", pady=8)
    ttk.Label(controls, text="Cached version").pack(side="left")
    versions = ttk.Combobox(controls, textvariable=version, state="readonly", width=23)
    versions.pack(side="left", padx=8)

    rows = {}
    cached = {}
    installed = {}

    def manager():
        selected_packs = [p.strip().upper() for p in enabled_packs.get().split(",") if p.strip()]
        if any(not (2 <= len(p) <= 16 and p.replace("-", "").isalnum()) for p in selected_packs):
            raise BIMMError("INVALID_ENABLED_PACK_ID")
        return BIMM(mods.get().strip(), library.get().strip(),
                    build.get().strip(), platform_var.get(), selected_packs)

    def selected_id():
        items = table.selection()
        if not items:
            raise BIMMError("SELECT_MOD_FIRST")
        return items[0]

    def attempt(action):
        try:
            return action()
        except (BIMMError, OSError, ValueError, KeyError, TypeError) as exc:
            status.set("Blocked: " + str(exc))
            messagebox.showerror("BIMM · no changes made", str(exc))
            return None

    def update_details(_event=None):
        try:
            selected = selected_id()
        except BIMMError:
            return
        row = rows[selected]
        choices = sorted(cached.get(selected, {}).keys())
        versions["values"] = choices
        version.set(choices[-1] if choices else "")
        lines = [
            row.get("name", selected) + " · " + row.get("creator", "Local import"),
            row.get("publisher_url") or "Local version library only",
            "Source status: " + row.get("release_status", "USER_IMPORTED_NOT_PUBLISHER_VERIFIED"),
            "Cached: " + (", ".join(choices) if choices else "none — import a local release first"),
            "Compatibility claims are user-supplied, not game certification."
        ]
        details.configure(state="normal")
        details.delete("1.0", "end")
        details.insert("1.0", "\n".join(lines))
        details.configure(state="disabled")

    def refresh():
        nonlocal rows, cached, installed
        prior = table.selection()[0] if table.selection() else None
        result = attempt(lambda: (manager().list_releases(), manager()._state()))
        if result is None:
            return
        releases, state = result
        cached = {}
        for item in releases:
            cached.setdefault(item["mod_id"], {})[item["version"]] = item
        installed = state["installed"]
        rows = {row["id"]: row for row in sources}
        for mod_id in cached:
            rows.setdefault(mod_id, {"name": mod_id, "creator": "Local import",
                                      "release_status": "USER_IMPORTED_LOCAL_FILES"})
        for item in table.get_children():
            table.delete(item)
        for mod_id, row in sorted(rows.items()):
            table.insert("", "end", iid=mod_id, values=(
                row.get("creator", "—"), row.get("name", mod_id),
                row.get("release_status", "LOCAL_CACHED"),
                installed.get(mod_id, {}).get("version", "—")))
        if prior in rows:
            table.selection_set(prior)
        update_details()
        status.set("Catalog updated. Nothing installed or altered by refresh.")

    def map_installed_mods():
        def op():
            # Reuse the canonical bounded read-only Mod Lab scanner; no second crawler.
            from betterinstincts.modlab import inspect_mods_root
            report = inspect_mods_root(mods.get().strip())
            summary = [
                f"Read-only inventory: {report['inspected_files']} mod files",
                f"Archive module overlap candidates: {len(report['module_overlap_candidates'])}",
                f"Unreadable/linked/other findings: {len(report['findings'])}",
                "No module/TGI overlap result constitutes actual game compatibility.",
                "First 40 inventoried files:"
            ] + [item["path"] for item in report["items"][:40]]
            details.configure(state="normal")
            details.delete("1.0", "end")
            details.insert("1.0", "\n".join(summary))
            details.configure(state="disabled")
            status.set("Mapped selected Mods folder read-only; no files or settings changed.")
        attempt(op)

    def health_view(*, external_report=None, better_exceptions_report=None):
        """Show read-only findings and evidence class, never one-click delete."""
        def op():
            from betterinstincts.bimm_health import inspect_health
            report = inspect_health(manager(), external_report=external_report,
                                    better_exceptions_report=better_exceptions_report)
            local = report["local"]
            window_health = tk.Toplevel(window)
            window_health.title("BIMM · Mod Health / evidence")
            window_health.geometry("930x620")
            window_health.minsize(650, 400)
            frame = ttk.Frame(window_health, padding=14)
            frame.pack(fill="both", expand=True)
            title = (f"Mod Health · {local['status']} · "
                     f"{local['files_hashed']}/{local['files_indexed']} identities hashed")
            ttk.Label(frame, text=title, font=("Segoe UI", 13, "bold"),
                      wraplength=850).pack(anchor="w")
            ttk.Label(
                frame,
                text=("Static local evidence only. No gameplay certification, automatic fixing, "
                      "private report upload or files changed."),
                wraplength=850).pack(anchor="w", pady=(6, 10))
            tabs = ttk.Notebook(frame)
            tabs.pack(fill="both", expand=True)

            def add_findings(tab_title, items, *, is_external=False):
                pane = ttk.Frame(tabs, padding=8)
                tabs.add(pane, text=tab_title)
                cols = ("severity", "code", "path", "evidence")
                rows = ttk.Treeview(pane, columns=cols, show="headings", height=15)
                for name, label, width in (
                    ("severity", "Severity", 100), ("code", "Finding", 230),
                    ("path", "Relative location / mod", 250),
                    ("evidence", "Evidence class", 260)):
                    rows.heading(name, text=label)
                    rows.column(name, width=width)
                scroll = ttk.Scrollbar(pane, orient="vertical", command=rows.yview)
                rows.configure(yscrollcommand=scroll.set)
                rows.pack(side="top", fill="both", expand=True)
                scroll.pack(side="right", fill="y")
                summary = tk.Text(pane, height=6, wrap="word")
                summary.pack(side="bottom", fill="x", pady=(7, 2))
                summary.configure(state="disabled")
                for i, finding in enumerate(items):
                    if is_external:
                        rows.insert("", "end", iid=str(i),
                                    values=("ADVISORY", finding["status"],
                                            finding.get("path") or finding.get("mod_id") or "—",
                                            finding["evidence"]))
                    else:
                        rows.insert("", "end", iid=str(i),
                                    values=(finding["severity"], finding["code"],
                                            finding.get("path") or "—", finding["evidence"]))

                def describe(_evt=None):
                    selected = rows.selection()
                    if not selected:
                        return
                    finding = items[int(selected[0])]
                    if is_external:
                        lines = [finding.get("note") or "Third-party/user-supplied advisory.",
                                 "Publisher or provider source has NOT been authenticated.",
                                 "No authority to install, delete, update or certify a Sims patch."]
                    else:
                        lines = [finding.get("detail") or finding["code"],
                                 "Suggested player next action: " + finding["suggested_action"],
                                 "Status: " + finding["evidence"],
                                 "No mutation has been performed."]
                    summary.configure(state="normal")
                    summary.delete("1.0", "end")
                    summary.insert("1.0", "\n".join(lines))
                    summary.configure(state="disabled")
                rows.bind("<<TreeviewSelect>>", describe)
                if items:
                    rows.selection_set("0")
                    describe()
                else:
                    summary.configure(state="normal")
                    summary.insert("1.0", "No findings in this category. This does not establish compatibility.")
                    summary.configure(state="disabled")
                return pane

            add_findings("Local findings (" + str(local["findings_total"]) + ")",
                         local["findings"])
            # First-party BIMM presentation; third-party reporter remains independent.
            be = report["better_exceptions"]
            be_pane = ttk.Frame(tabs, padding=12)
            tabs.add(be_pane, text="Better Exceptions")
            be_data = be["report"]
            be_rows = (
                ("Mod filename candidate", be["installed_archive"]["status"]),
                ("Script runtime loaded", be["installed_archive"]["runtime_loaded"]),
                ("Verified installed version", be["installed_archive"]["version"]),
                ("Report evidence", be_data["status"]),
                ("Reported version", be_data.get("reported_version", "NOT_PROVIDED")),
                ("Reported game build", be_data.get("reported_game_build", "NOT_PROVIDED")),
                ("Build comparison", be["build_alignment"]),
                ("Exception signature", be_data.get("incident_code", "NOT_PROVIDED")),
                ("Mod attribution", be_data["mod_attribution"]),
                ("Cause confidence (self-reported)",
                 str(be_data.get("reported_possible_cause_confidence_pct")) + "%"
                 if be_data.get("reported_possible_cause_confidence_pct") is not None else "UNKNOWN"),
                ("Related BetterInstincts issue",
                 str(be_data.get("related_existing_issue") or "NOT_LINKED")),
            )
            for field, value in be_rows:
                ttk.Label(be_pane, text=f"{field}: {value}",
                          wraplength=800).pack(anchor="w", pady=4)
            ttk.Label(be_pane,
                      text="Diagnostics are advisory only. Creator ownership, mod identity, "
                           "actual game loading and causal attribution are independent. "
                           "No updates, file edits, game input or uploads occurred.",
                      wraplength=800).pack(anchor="w", pady=(10, 0))
            external = report["external"]
            add_findings("External advice (" + str(len(external["entries"])) + ")",
                         external["entries"], is_external=True)
            ttk.Label(
                frame,
                text=("External data: " + external["status"] +
                      ((" · source " + external["source_name"]) if "source_name" in external else "") +
                      ((" · STALE") if external.get("stale") else "") +
                      " · Never overrides local evidence."),
                wraplength=850).pack(anchor="w", pady=6)
            status.set("Health read only: " + str(local["findings_total"]) +
                       " local findings, " + str(len(external["entries"])) +
                       " unverified external entries. No changes.")
        attempt(op)

    def import_health_advice():
        selected = filedialog.askopenfilename(
            title="Choose a normalized local advisory JSON (no upload)",
            filetypes=[("JSON health advice", "*.json")])
        if selected:
            health_view(external_report=selected)

    def import_better_exceptions():
        selected = filedialog.askopenfilename(
            title="Choose Better Exceptions Full Report HTML (local only)",
            filetypes=[("Better Exceptions HTML report", "*.html")])
        if selected:
            health_view(better_exceptions_report=selected)

    def show_planning_report(report, *, title):
        """Separate descriptive evidence from user-authorized install actions."""
        popup = tk.Toplevel(window)
        popup.title("BIMM · " + title + " · preview only")
        popup.geometry("980x650")
        popup.minsize(680, 450)
        frame = ttk.Frame(popup, padding=14)
        frame.pack(fill="both", expand=True)
        ttk.Label(frame, text=title, font=("Segoe UI", 14, "bold")).pack(anchor="w")
        ttk.Label(frame, text=("READ ONLY · Locally cached claims and SHA-verified bytes, "
                               "not publisher-authenticated Sims compatibility. "
                               "No installs, removals or automatic switching."),
                  wraplength=920).pack(anchor="w", pady=(5, 12))
        ttk.Label(frame, text="Assessment: " + report["status"],
                  font=("Segoe UI", 11, "bold")).pack(anchor="w", pady=(0, 8))
        tabs = ttk.Notebook(frame)
        tabs.pack(fill="both", expand=True)

        def table_tab(name, columns, rows):
            pane = ttk.Frame(tabs, padding=7)
            tabs.add(pane, text=name)
            if not rows:
                ttk.Label(pane, text="No entries in this category.").pack(anchor="w")
                return
            tree = ttk.Treeview(pane, columns=columns, show="headings", height=12)
            for column in columns:
                tree.heading(column, text=column.replace("_", " ").title())
                tree.column(column, width=max(115, 760 // len(columns)), stretch=True)
            for item in rows[:200]:
                tree.insert("", "end", values=tuple(
                    ", ".join(str(x) for x in item.get(col, []))
                    if isinstance(item.get(col), list) else str(item.get(col, "—"))
                    for col in columns))
            scrollbar = ttk.Scrollbar(pane, orient="vertical", command=tree.yview)
            tree.configure(yscrollcommand=scrollbar.set)
            tree.pack(side="left", fill="both", expand=True)
            scrollbar.pack(side="right", fill="y")

        if "nodes" in report:
            table_tab("Mods / patch", ("mod_id", "version", "patch_evidence", "missing_packs"),
                      report["nodes"])
            table_tab("Dependencies", ("from", "to", "selected_version", "status"),
                      report["dependencies"])
            table_tab("Proposed changes", ("mod_id", "action", "from", "to"),
                      report["changes"])
        else:
            table_tab("Migration candidates",
                      ("mod_id", "current_version", "suggested_version", "status"),
                      report["actions"])
            graph = report["cohort_graph"]
            table_tab("Cohort dependencies", ("from", "to", "selected_version", "status"),
                      graph["dependencies"])
            table_tab("Version changes", ("mod_id", "action", "from", "to"),
                      graph["changes"])
        from tkinter.scrolledtext import ScrolledText
        evidence = ScrolledText(frame, height=9, wrap="word")
        evidence.pack(fill="both", expand=False, pady=(10, 0))
        details = (report if "nodes" in report else report["cohort_graph"])
        evidence.insert("1.0", json.dumps({
            "blockers": details["blockers"], "warnings": details["warnings"],
            "cycles": details["cycles"],
            "reverse_dependents": details["reverse_dependents"],
            "proof_ceiling": report["proof_ceiling"],
            "automatic_switch_authorized": report.get("automatic_switch_authorized", False),
        }, indent=2, sort_keys=True))
        evidence.configure(state="disabled")

    def explain_dependencies():
        def op():
            from betterinstincts.bimm_planner import dependency_graph
            raw = simpledialog.askstring(
                "Dependency & impact graph",
                "Optional what-if changes, comma-separated mod_id=version or mod_id=REMOVE.\n"
                "Leave blank for currently installed releases. Nothing is applied.",
                parent=window)
            if raw is None:
                return
            changes = {}
            for entry in raw.split(",") if raw.strip() else ():
                parts = entry.strip().split("=", 1)
                if len(parts) != 2 or not parts[0].strip() or not parts[1].strip():
                    raise BIMMError("INVALID_GRAPH_SELECTION")
                mod_id, proposed = (v.strip() for v in parts)
                if mod_id in changes:
                    raise BIMMError("DUPLICATE_GRAPH_SELECTION")
                changes[mod_id] = None if proposed.upper() == "REMOVE" else proposed
            report = dependency_graph(manager(), selections=changes)
            show_planning_report(report, title="Dependency & impact graph")
            status.set("Dependency analysis only · " + report["status"] +
                       " · no changes made.")
        attempt(op)

    def forecast_patch():
        def op():
            from betterinstincts.bimm_planner import patch_migration
            target = simpledialog.askstring(
                "Patch migration preview",
                "Target exact four-field Sims game build:",
                initialvalue=build.get(), parent=window)
            if not target:
                return
            chosen_packs = simpledialog.askstring(
                "Target pack set",
                "Enabled target pack IDs, comma-separated (blank = no packs).\n"
                "These are player-supplied claims, not detected DLC.",
                initialvalue=enabled_packs.get(), parent=window)
            if chosen_packs is None:
                return
            report = patch_migration(
                manager(), target_build=target.strip(),
                target_packs=[p.strip().upper() for p in chosen_packs.split(",") if p.strip()])
            show_planning_report(report, title="Patch migration · " + report["target_game_build"])
            status.set("Patch migration forecast only · " + report["status"] +
                       " · no changes made.")
        attempt(op)

    def save_named_preset():
        def op():
            from betterinstincts.bimm_presets import create_preset
            chosen = simpledialog.askstring(
                "Save named BIMM setup", "Choose a unique short profile ID (lowercase letters, numbers, - or _).\n"
                "This only writes an immutable snapshot to the selected BIMM library.",
                parent=window)
            if not chosen:
                return
            app = manager()
            count = len(app._state()["installed"])
            if not messagebox.askyesno(
                    "Save local preset only",
                    f"Record {count} BIMM-managed mod versions as '{chosen}'?\n"
                    "This cannot overwrite a preset; foreign Mods and saves are untouched."):
                return
            outcome = create_preset(app, chosen.strip())
            status.set(f"Saved named local preset {outcome['name']} ({outcome['mods']} mods).")
        attempt(op)

    def restore_named_preset():
        def op():
            from betterinstincts.bimm_presets import (
                list_presets, preview_preset, restore_preset
            )
            app = manager()
            names = [p["name"] for p in list_presets(app)]
            if not names:
                raise BIMMError("SAVE_A_NAMED_PRESET_FIRST")
            chosen = simpledialog.askstring(
                "Restore named BIMM setup",
                "Choose a saved setup ID:\n" + ", ".join(names[:30]) +
                "\nRestoration reverts only BIMM-owned Mods, with recoverable history.",
                parent=window)
            if chosen is None:
                return
            if chosen.strip() not in names:
                raise BIMMError("PRESET_NOT_SELECTED")
            plan = preview_preset(app, chosen.strip())
            show_planning_report(plan["graph"], title="Preset · " + chosen.strip())
            diff = plan["graph"]["changes"]
            message = ("Restore preset '" + chosen.strip() +
                       "' using one recoverable BIMM-owned cohort transaction?\n"
                       + json.dumps(diff, indent=2) +
                       "\nForeign Mods and protected saves remain untouched.")
            if not messagebox.askyesno("Review the exact preset changes", message):
                return
            if not admit_game_stopped():
                return
            outcome = restore_preset(app, chosen.strip(), game_stopped=True)
            refresh()
            status.set(outcome["status"] + " · Named preset restored; game proof not claimed.")
        attempt(op)

    def import_local():
        def op():
            selected = selected_id()
            paths_selected = filedialog.askopenfilenames(
                title="Choose exact local .package / .ts4script files",
                filetypes=[("Sims mod files", "*.package *.ts4script")])
            if not paths_selected:
                return
            chosen_version = simpledialog.askstring("Release", "Exact publisher release version to label:")
            if not chosen_version:
                return
            known = simpledialog.askstring(
                "Compatibility evidence",
                "Verified exact Sims builds, comma-separated (blank = unknown; never guessed):")
            if known is None:
                return
            builds = [x.strip() for x in known.split(",") if x.strip()]
            result = manager().import_release(selected, chosen_version, paths_selected, builds=builds)
            refresh()
            status.set("Imported local files into BIMM library (not into the game).")
            messagebox.showinfo("BIMM · imported", f"{result['mod_id']} {result['version']} cached; not installed.")
        attempt(op)

    def admit_game_stopped():
        return messagebox.askyesno(
            "Game must be stopped",
            "Have you completely closed The Sims 4 (including mod loaders)?\n"
            "BIMM cannot certify that from this portable GUI.\n"
            "Continue with a recoverable change to BIMM-owned files only?")

    def install():
        def op():
            selected, chosen = selected_id(), version.get()
            if not chosen:
                raise BIMMError("CACHE_A_LOCAL_RELEASE_FIRST")
            app = manager()
            entry = cached[selected][chosen]
            unknown = app.build not in entry["builds"]
            allow_unknown = False
            if unknown:
                allow_unknown = messagebox.askyesno(
                    "Unverified exact build",
                    "There is no verified compatibility claim for this exact build.\n"
                    "Install manually anyway? Auto-switching cannot select this version.")
                if not allow_unknown:
                    return
            preview = app.preview(selected, chosen, allow_unknown=allow_unknown)
            if not messagebox.askyesno("Preview version change",
                    json.dumps({k: preview[k] for k in ("game_build", "current", "proposed")}, indent=2)):
                return
            if not admit_game_stopped():
                return
            outcome = app.install(selected, chosen, game_stopped=True, allow_unknown=allow_unknown)
            refresh()
            status.set(outcome["status"] + " · Game certification not claimed.")
        attempt(op)

    def install_cohort():
        def op():
            raw = simpledialog.askstring(
                "Atomic multi-mod profile",
                "Install/switch several cached releases together.\n"
                "Enter comma-separated mod_id=version pairs; use mod_id=REMOVE to uninstall.\n"
                "Dependencies are checked against the entire proposed group.")
            if not raw:
                return
            changes = {}
            for entry in raw.split(","):
                parts = entry.strip().split("=", 1)
                if len(parts) != 2 or not parts[0].strip() or not parts[1].strip():
                    raise BIMMError("INVALID_COHORT_SELECTION")
                mod_id, desired = (x.strip() for x in parts)
                if mod_id in changes:
                    raise BIMMError("DUPLICATE_COHORT_MOD")
                changes[mod_id] = None if desired.upper() == "REMOVE" else desired
            app = manager()
            allow_unknown = False
            try:
                plan = app.plan_profile(changes)
            except BIMMError as exc:
                if "GAME_BUILD_CLAIM_UNKNOWN_ACK_REQUIRED" not in str(exc):
                    raise
                allow_unknown = messagebox.askyesno(
                    "Unknown patch evidence",
                    "One or more versions lack verified exact-build claims.\n"
                    "Approve a MANUAL cohort install anyway (never automatic)?")
                if not allow_unknown:
                    return
                plan = app.plan_profile(changes, allow_unknown=True)
            if not messagebox.askyesno(
                    "One reversible version cohort",
                    json.dumps({k: plan[k] for k in ("before", "after", "game_build")}, indent=2)):
                return
            if not admit_game_stopped():
                return
            outcome = app.apply_profile(changes, game_stopped=True, allow_unknown=allow_unknown)
            refresh()
            status.set(outcome["status"] + " · Cohort applied as one archived transaction.")
        attempt(op)

    def uninstall():
        def op():
            selected = selected_id()
            if not messagebox.askyesno("Remove BIMM-managed release",
                                       "Uninstall " + selected + " from BIMM's managed folder?\n"
                                       "An archived copy remains in the separate BIMM library."):
                return
            if not admit_game_stopped():
                return
            result = manager().uninstall(selected, game_stopped=True)
            refresh()
            status.set(result["status"] + " · Foreign mod files and saves untouched.")
        attempt(op)

    def pin():
        def op():
            chosen = version.get()
            if not chosen:
                raise BIMMError("SELECT_CACHED_VERSION_TO_PIN")
            selected = selected_id()
            if not messagebox.askyesno("Pin exact build",
                                       f"Approve cached {selected} {chosen} for {build.get()}?\n"
                                       "This does not enable automatic changes."):
                return
            manager().pin(selected, chosen)
            status.set(f"Pinned {selected} {chosen} for exact build; no install performed.")
        attempt(op)

    def toggle_auto():
        def op():
            current = manager()._state()["auto_enabled"]
            if not messagebox.askyesno("Change auto reconciliation",
                    "Enable user-initiated automatic reconciliation of exact approved pins?\n"
                    "No background service, auto-download or unverified versions." if not current
                    else "Disable approved-pin reconciliation?"):
                return
            outcome = manager().set_auto(not current)
            status.set("Reconciliation opt-in: " + ("ON" if outcome["enabled"] else "OFF"))
        attempt(op)

    def reconcile():
        def op():
            if not messagebox.askyesno("Apply approved version matrix",
                    "Apply only explicitly pinned local releases for this exact game build?"):
                return
            if not admit_game_stopped():
                return
            result = manager().reconcile(game_stopped=True)
            refresh()
            status.set(result["status"] + " · Pinned versions only.")
        attempt(op)

    def recover():
        def op():
            if not admit_game_stopped():
                return
            result = manager().recover(game_stopped=True)
            refresh()
            status.set(result["status"])
        attempt(op)

    def inspect_repository():
        def op():
            selected = selected_id()
            from betterinstincts.bimm import github_repository_releases
            report = github_repository_releases(selected)
            lines = [report["repository"], report["status"],
                     "No release tag or asset implies Sims patch compatibility."]
            for release in report["releases"][:15]:
                artifacts = ", ".join(a["name"] for a in release["assets"][:5]) or "no attached assets"
                lines.append(f"{release['tag']} · {artifacts}")
            details.configure(state="normal")
            details.delete("1.0", "end")
            details.insert("1.0", "\n".join(lines))
            details.configure(state="disabled")
            status.set(f"Inspected {len(report['releases'])} public GitHub releases. No download or mutation.")
        attempt(op)

    def publisher():
        def op():
            row = rows[selected_id()]
            url = row.get("publisher_url")
            if not url:
                raise BIMMError("NO_PUBLISHER_URL")
            webbrowser.open(url, new=2)
            status.set("Publisher opened. BIMM did not download or run anything.")
        attempt(op)

    table.bind("<<TreeviewSelect>>", update_details)
    buttons = ttk.Frame(shell)
    buttons.pack(fill="x")
    for index, (title, callback) in enumerate((
        ("Refresh", refresh), ("Map Mods", map_installed_mods), ("Health scan", health_view),
        ("Dependency graph", explain_dependencies), ("Patch forecast", forecast_patch),
        ("Save preset", save_named_preset), ("Restore preset", restore_named_preset),
        ("Import advice", import_health_advice),
        ("Better Exceptions", import_better_exceptions), ("Import local mod", import_local),
        ("Install / switch", install), ("Install cohort", install_cohort), ("Uninstall", uninstall),
        ("Pin version", pin), ("Auto opt-in", toggle_auto),
        ("Apply pinned", reconcile), ("Recover", recover),
        ("Inspect GitHub", inspect_repository), ("Publisher site", publisher))):
        ttk.Button(buttons, text=title, command=callback).grid(
            row=index // 6, column=index % 6, sticky="ew", padx=3, pady=4)
    for column in range(6):
        buttons.columnconfigure(column, weight=1)
    ttk.Label(shell, textvariable=status, wraplength=960).pack(fill="x", pady=(6, 0))
    # Populate source cards even if no Mods root has been selected.
    for row in sources:
        rows[row["id"]] = row
        table.insert("", "end", iid=row["id"], values=(
            row["creator"], row["name"], row["release_status"], "—"))
    window.mainloop()
