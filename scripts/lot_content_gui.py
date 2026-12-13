"""Operator-launched native Tk file-picker for BetterInstincts original lot intake.

No background scanning, host game effects, credential collection or auto install.
The profile system is the existing installation_profiles owner; import is
explicitly confirmed after a dry-run inspection with recovery status.
"""
from __future__ import annotations

import json
from pathlib import Path

from betterinstincts.installation_profiles import view, InstallationProfileError
from betterinstincts.lot_artifact_intake import inspect, LotArtifactError
from betterinstincts.content_workspace import stage_artifact, ContentWorkspaceError


def choose_lot_file(parent, *, filedialog):
    return filedialog.askopenfilename(
        parent=parent, title="Choose an original Sims 4 lot ZIP or Tray file",
        filetypes=[
            ("The Sims 4 lots and custom content", "*.zip *.trayitem *.blueprint *.bpi *.package *.room *.rmi *.ts4script"),
            ("All files", "*.*"),
        ],
    )


def inspect_selection(path: str) -> dict:
    """Read one operator-selected source; does not mutate the game or profile."""
    return inspect(Path(path))


def gui() -> int:
    try:
        import tkinter as tk
        from tkinter import filedialog, messagebox, ttk
        root = tk.Tk()
    except (ImportError, RuntimeError, OSError) as exc:
        raise ContentWorkspaceError("LOT_FILE_PICKER_UNAVAILABLE") from exc
    except Exception as exc:
        raise ContentWorkspaceError("LOT_FILE_PICKER_UNAVAILABLE") from exc
    root.title("BetterInstincts · Lot & Content Intake")
    root.geometry("700x480")
    frame = ttk.Frame(root, padding=18)
    frame.pack(fill="both", expand=True)
    ttk.Label(frame, text="Import an original Sims 4 lot", font=("Segoe UI", 16, "bold")).pack(anchor="w")
    ttk.Label(frame, text="Read-only inspection first. Files stay outside the game; nothing is uploaded to Google Drive automatically.",
              wraplength=640).pack(anchor="w", pady=(5, 16))
    profile_var = tk.StringVar()
    select = ttk.Combobox(frame, textvariable=profile_var, state="readonly")
    profile_state = view()
    select["values"] = profile_state["profiles"]
    profile_var.set(profile_state["active_profile"])
    select.pack(anchor="w", fill="x", pady=(0, 12))
    source_var = tk.StringVar()
    ttk.Label(frame, textvariable=source_var, wraplength=640).pack(anchor="w")
    report = tk.Text(frame, height=12, state="disabled", wrap="word")
    report.pack(fill="both", expand=True, pady=(10, 12))
    message = tk.StringVar(value="Select an original ZIP or Tray component.")
    ttk.Label(frame, textvariable=message).pack(anchor="w", pady=(0, 12))
    selected = {"path": None, "sha": None}

    def show(details: dict):
        report.configure(state="normal")
        report.delete("1.0", "end")
        report.insert("end", json.dumps(details, indent=2, sort_keys=True))
        report.configure(state="disabled")

    def choose():
        path = choose_lot_file(root, filedialog=filedialog)
        if not path:
            return
        selected["path"] = None
        selected["sha"] = None
        try:
            result = inspect_selection(path)
        except (LotArtifactError, OSError, ValueError) as exc:
            message.set("File rejected by safety inspection.")
            show({"state": "INSPECTION_REJECTED", "reason": str(exc)})
            return
        selected["path"], selected["sha"] = path, result["source_sha256"]
        source_var.set(Path(path).name)
        show({k: result[k] for k in ("source_type", "bundle_status", "component_count",
                                    "tray_lot_metadata", "native_geometry_state", "source_sha256")})
        message.set("Inspected. Review status before confirming private profile staging.")

    def stage():
        if not selected["path"]:
            message.set("Choose a file and inspect it first.")
            return
        if not messagebox.askyesno("Stage privately?",
                "Copy this inspected file to the chosen private BetterInstincts profile?\n"
                "No Sims game folder or Google Drive file will be changed.", parent=root):
            return
        try:
            fresh = inspect_selection(selected["path"])
            if fresh["source_sha256"] != selected["sha"]:
                message.set("Source changed since preview; inspect again before staging.")
                return
            # stage_artifact checks the source a second time and verifies bytes
            # against its own digest while copying into private content storage.
            result = stage_artifact(selected["path"], profile_id=profile_var.get(), apply=True)
            if result["source_sha256"] != fresh["source_sha256"]:
                message.set("Source changed during staging; review the private snapshot.")
                return
            message.set("Private staging verified. Original unchanged; game and cloud unchanged.")
            show(result)
        except (LotArtifactError, ContentWorkspaceError, InstallationProfileError, OSError, ValueError):
            message.set("Staging stopped safely. No game or cloud write occurred.")

    actions = ttk.Frame(frame)
    actions.pack(fill="x")
    ttk.Button(actions, text="Choose & inspect", command=choose).pack(side="left")
    ttk.Button(actions, text="Stage privately", command=stage).pack(side="right")
    root.mainloop()
    return 0


def main() -> int:
    try:
        return gui()
    except (ContentWorkspaceError, InstallationProfileError):
        print("LOT_FILE_PICKER_UNAVAILABLE")
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
