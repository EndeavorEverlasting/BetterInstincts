# BetterInstincts — Original lot and custom-content workspace (Eleventh Gear #417)

**User goal:** supply exact Sims 4 lots to agents across ChatGPT, Windows and future mobile hosts, and compare genuine lot structure instead of inferring it from camera projections. Preserve independent operator profiles, portable custom content and a private Google Drive sync destination. **No EA game data is modified by this capability.**

**Source contracts:** [lot-artifact-intake](../contracts/lot-artifact-intake.v1.json), [content-workspace](../contracts/content-workspace.v1.json), [lot-geometry-source](../contracts/lot-geometry-source.v1.json), [BI Feature Atlas](FEATURE_ATLAS.md). **Existing owners:** installation_profiles.py for identity/settings; lot_floor_map.py for profile+lot navigation; build_library_checkpoint.py for actual game structure backup; lot_geometry_source contract for the future native decoder.

## How to send a lot to any adapter

In the game, use **Save Lot to My Library** and identify that lot's exported **Tray** components. An individual lot normally contains one **.trayitem**, one **.blueprint**, and several **.bpi** files. Place those files together into one ZIP without bundling unrelated households or lots. Use the exact original ZIP, not a screenshot. Community documentation: [ModTheSims upload requirements](https://guidelines.modthesims.info/rubrics/3914/ts4/) and [The Sims 4 Modders Reference on file types](https://thesims4moddersreference.org/reference/file-types/). A user can upload the resulting ZIP into ChatGPT or into the **Lots — Original & Versioned** folder of the private canonical BetterInstincts Drive workspace. A file merely placed in Drive is not yet imported into the Windows game.

On any runtime with the checked-out repository and Python 3.11+, execute:

    python -m scripts.lot_content inspect --source /explicit/path/GibbiPointOriginal.zip

The response shows component kinds, SHA-256, and **bounded native `.trayitem` Exchange metadata** when readable (lot identity/name, width and depth). A complete-lot status remains **candidate** until checked against the real game; the `.blueprint` wall/floor/pool contents are still opaque. It refuses ZIP traversal, disallowed file extensions, symlinks, unsupported nested files, duplicate case-insensitive names, oversized members and excessive compression ratios. **It does not parse or guess wall/room/pool positions from raw .blueprint.** Custom-content .package and .ts4script files are inventory-only quarantine candidates and never executed.

For a single unzipped group, pass the **explicit directory** to the inspector. To stage that group, ZIP it first so original bytes are immutable as one artifact.

## Operator-owned local profiles

The existing installation-profile CLI remains the only profile registry:

    python -m scripts.instance_settings create personal
    python -m scripts.instance_settings choose personal

Stage the supplied ZIP without touching the game:

    python -m scripts.lot_content stage --profile personal --source /explicit/path/GibbiPointOriginal.zip
    python -m scripts.lot_content stage --profile personal --source /explicit/path/GibbiPointOriginal.zip --apply
    python -m scripts.lot_content profile --profile personal

The first stage command is DRY RUN by default. --apply copies one original file to the selected profile's content-addressed local private store, creates an atomic immutable index entry and returns a source SHA and revision. Existing same-hash blobs are idempotent. Same-name/different-hash objects, symlink/junction paths, unexpected files, malformed indexes and stale expected revisions fail closed. The source original, EA Tray, Mods, Saves, and other operator profiles remain unchanged.

Default host locations:
- **Windows:** %LOCALAPPDATA%/BetterInstincts/content/profiles/PROFILE/objects
- **Linux:** $XDG_DATA_HOME/betterinstincts/content/profiles/PROFILE/objects (default ~/.local/share)
- **macOS:** ~/Library/Application Support/BetterInstincts/content/profiles/PROFILE/objects

Mobile/web file picker adapters should materialize user-selected files into a sandbox and then invoke the same bounded inspector; Android/iOS picker integration is not yet implemented. No recursive scan, daemon, autorun, cloud default, injection into EA, or altered OS service is permitted.

## Windows native file-picker prototype

Operators who prefer not to type source paths can launch the isolated Tk file picker from the repository:

    py -3 -m scripts.lot_content_gui

It lists existing BetterInstincts profile IDs (does not create a competing user registry), lets the operator choose a ZIP or Tray/CC file, safely previews component and native TrayMetadata results, and requires a second explicit confirmation to stage a copy in the chosen private profile. The source is rehashed before staging. It never uploads to Drive, installs to The Sims 4 or modifies game settings. Opening or cancelling the window is read-only. Windows GUI operation and operator usability are not native-certified by Linux CI.

## Windows PowerShell prototype

From the repository root:

    powershell -NoProfile -File scripts/windows/Invoke-BetterInstinctsLotIntake.ps1 -Source "C:\path\to\lot.zip"

To stage into a named BetterInstincts profile, with one explicit user action:

    powershell -NoProfile -File scripts/windows/Invoke-BetterInstinctsLotIntake.ps1 -Source "C:\path\to\lot.zip" -Action stage -Profile personal -Apply

The wrapper uses the same Python CLI. The code is ready for native Windows execution testing, but has NOT been observed executing on the operator's computer; no claim of GUI installation or in-game effect.

## Optional Google Drive sync, with private authority

A private owner-only **BetterInstincts — Canonical Workspace** folder and five subfolders have been created and checked via an authenticated Drive provider. Do not put private lot profiles into the previously shared The Sims 4 folder. Original Google Drive IDs and OAuth tokens belong only in private operator configuration or the authenticated account; they are **not** committed to the public repository.

The Drive transport is an explicit bearer-token *port*, not an OAuth login UI. A trusted host broker must provide a short-lived token at invocation. Never print, commit, paste into a shell command, save in the index or attach credentials to a PR. No network call occurs from inspect, stage, profile, geometry or sync-plan. For an authenticated sync:

    python -m scripts.lot_content sync-upload --profile personal --folder-id PRIVATE_FOLDER_ID --approve

The host broker must populate the BETTERINSTINCTS_DRIVE_ACCESS_TOKEN environment variable. The command verifies the folder is private, lists remote filenames and SHA properties, stops on conflicts, creates **only missing items**, and individually verifies provider item ID, parent folder, remote bytes/MD5, size and SHA app-property. Remote upsert/overwrite/delete is deliberately unavailable. The same command can be called after a successful, admitted host build or certification milestone; **nothing currently schedules it or runs it in the background**.

For a remote-to-host transfer, also explicitly approve a known remote file ID, name and SHA:

    python -m scripts.lot_content sync-download --profile personal --folder-id PRIVATE_FOLDER_ID --remote-id REMOTE_FILE_ID --filename HASH.blueprint --sha256 HASH --approve

The download is verified against remote metadata and bytes and placed in the profile-private **inbox** quarantine. It is NOT installed into the live Sims game, not made into an active profile asset, and not executed. Inspect and stage it separately. Any remote conflict, duplicated name, unverified privacy, failed readback, missing broker token, hostile path or incomplete transfer stops rather than guessing success.

The pure planning function is also accessible without a token:

    python -m scripts.lot_content sync-plan --profile personal --remote-index /explicit/private/remote-list.json

This input must be an explicit JSON object with a files array matching Drive's read-only list shape. No runtime automatically watches the Drive folder. The lifecycle may invoke sync only after a future host adapter has independently verified operator permission and effect safeguards.

## Why lot geography is still a separate decoder gate

The previous lot_geometry_source contract is a **RESEARCH_STUB_NO_PARSER**, not a working blueprint parser. The new lot_artifact_intake records which original components exist and hashes their bytes; the lot_geometry_adapter accepts a separate, **source-hash-bound** JSON coordinate observation from a reviewed native decoder:

    {
      "schema": "betterinstincts.lot-geometry-observation/v1",
      "source_sha256": "64 hexadecimal characters matching inspected original",
      "coordinate_frame": "LOT_TILE",
      "decoder_id": "reviewed-decoder-id",
      "width": 64,
      "depth": 64,
      "features": [
        {"id": "POOL_A", "kind": "POOL", "x": 5, "y": 10, "story": "BASEMENT_1"},
        {"id": "WALL_TEST", "kind": "WALL", "x": 55, "y": 10, "story": "BASEMENT_2"}
      ]
    }

Run:

    python -m scripts.lot_content geometry --evidence /explicit/private/coords.json --source-sha256 THE_INSPECTED_ORIGINAL_HASH

The pure reducer checks bounds, source digest and opposite-region grid coordinates but labels output **UNVERIFIED_DECLARED_COORDINATES** unless an independent trusted original-provider receipt is supplied by a review boundary. A sidecar from an untrusted host never manufactures an EA-native extraction or pool/terrain root cause. After acquiring the latest actual original lot, the future native decoder owner must implement read-only actual .blueprint tile extraction with exact game-build provenance, independent tests and no protected saved-game read. Until then the screenshot/video correction on issue #412 stands.

## Uninstall / provenance / handoff

A BetterInstincts executable uninstall leaves user content in the private local data directory intact. A future explicit cleanup must inventory, archive and verify a recoverable copy, then obtain operator authorization; arbitrary deletion is not a safety mechanism. Private Drive originals are never silently overwritten. Repo source and synthetic test fixtures can be reverted without moving or deleting personal content.

**Proof boundaries:** source committed != unit tested != merged != Windows PowerShell executed != Google Drive upload read back != native lot geometry parsed != game room/floor/stairs certified.

**Native successor requirements:** bind the downloaded original ZIP's SHA, inspect components, identify exact Sims patch and authorized native .blueprint decoder, produce sourced tile coordinates for pool and blocked wall, independently check their distance, and compare wall/floor/terrain graphs against the second and third video evidence. Preserve the pool, original game save and protected slot. Issue [#417](https://github.com/EndeavorEverlasting/BetterInstincts/issues/417) owns adapter progression; [#412](https://github.com/EndeavorEverlasting/BetterInstincts/issues/412) owns the gameplay failure/repair.

## Optional native .blueprint structure decoding prototype

The bounded file/metadata inspector does not decode walls, but a second optional [MIT-licensed LlamaLogic .NET architecture decoder prototype](NATIVE_LOT_DECODER.md) now reads original `.blueprint` wall blocks, pool types, level/floor flags and X/Z segment coordinates when compiled and executed on a host with .NET 8. To avoid extracting to EA or worktree folders, the Python bridge accepts an explicit ZIP and streams its single validated blueprint member into .NET stdin. It is not run by default, does not restore NuGet silently, and must pass independent host/actual-lot verification before treating returned positions as native evidence. Command: `python -m scripts.lot_native --source /explicit/original/lot.zip` after a separately approved one-time `dotnet restore` and `dotnet build`.
