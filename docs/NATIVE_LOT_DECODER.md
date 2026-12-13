# Native Sims 4 Lot Decoder Prototype — cross-platform .NET seam

**Owner:** [Eleventh Gear #417](https://github.com/EndeavorEverlasting/BetterInstincts/issues/417). **Architecture library:** [LlamaLogic.Architecture 1.0.0](https://www.nuget.org/packages/LlamaLogic.Architecture/1.0.0) (MIT), [API docs](https://llama-logic.github.io/LlamaLogic/architecture/LlamaLogic.Architecture.Blueprint.html). This is a pinned third-party native binary reader, not an EA patch or a parser invented from screenshots. No third-party dependency is copied into Git.

## Native value

The documented Blueprint.Decode() API exposes a lot's WallBlocks. A WallBlock has BlockType (including Pool), Level, HasFloor, BaseElevation, FloorHeightOffset, PlexId and loops of segments with X/Z tile coordinates. The library also exposes Floors, SecondaryFloors, PoolSurfaces, Stairs, TerrainHeights and Plexes. Those semantics are materially stronger than camera-only estimates when identifying basement wall/pool distance and floor block state.

The optional C# source native_lot_decoder/Program.cs uses Blueprint.Decode() on an explicitly supplied original .blueprint, extracting bounded wall-block, pool and floor-flag metadata. It targets .NET 8 and pins LlamaLogic.Architecture 1.0.0. No game resources are modified; no .save, EA Tray, player input, Windows settings or provider sync is touched. The dependency is not bundled.

Python source betterinstincts/native_lot_bridge.py is a fixed-argv subprocess boundary. It accepts one explicitly chosen .blueprint or validated single-lot ZIP; for ZIP it sends the member to .NET stdin **without extracting**. Validates both original bundle and native member SHA-256, output schema, pool/room block types, X/Z bounds, counts and claimed non-gameplay effect. Bad source, binary or output fails closed.

## Local operator/host command

On an authorized host with licensed .NET 8 SDK (not installed by this script), restore the pinned dependency once:

    dotnet restore native_lot_decoder/BetterInstincts.LotDecoder.csproj
    dotnet build native_lot_decoder/BetterInstincts.LotDecoder.csproj --no-restore

For a specifically selected exported original lot:

    python -m scripts.lot_native --source "C:\path\to\GibbiPointOriginal.zip"

This invokes dotnet run with --no-restore and no shell; the bridge passes original blueprint bytes through stdin and returns decoded block polygons and floor flags, plus source hash and evidence ceiling. Windows subprocess suppresses an intrusive CLI window. The target wall can be selected by block ID and matched to a video/annotated location in a follow-up; no automatic guess of the failing wall.

## Proof and handoff

- **Source written:** C# decoder, portable Python bridge/CLI, synthetic fake-host tests, versioned docs and contracts.
- **Not locally C# compiled:** This isolated ChatGPT runtime does not have the .NET SDK. No Windows host execution or actual EA binary-read proof is claimed. Native source must be built on a qualifying host and tested against a genuine exported lot (not a protected save).
- **Not game certified:** Decoding architecture does not prove in-game roof/floor recognition, stairs navigation, a specific EA settings root cause or an actual gameplay fix.
- **Privacy:** User lot binaries and decoded JSON belong in private profile/Drive, not tracked Git; native build bin/obj are ignored. No background restore or global SDK changes.

The native successor is to check the actual versioned original GIBBI POINT lot: compare Pool blocks with opposite-side failed Wall blocks, relevant Plexes/PlexGroups, HasFloor and FloorHeightOffset, PoolSurfaces and TerrainHeights, then validate selected findings against the live game and independent evidence. Keep #412 and #417 open until those tests succeed.

## Select and compare native wall versus pool block positions

After the local agent has decoded a real lot and identified the target wall block from its lot tile polygons, it can request a deterministic spatial comparison:

    python -m scripts.lot_native --source "C:\\path\\to\\GibbiPointOriginal.zip" --wall-block-id 12

If more than one pool block is present, supply a known --pool-block-id to avoid conflating different pools. This comparator uses the chosen block's loop X/Z bounding-box centers and original lot dimensions. It returns OPPOSITE_LOT_REGIONS, NEAR_IN_TILE_GRID_NOT_CAUSAL, or SEPARATED_NOT_OPPOSITE_QUARTILES, together with the target block level/HasFloor and a source SHA. It does **not** select the failed wall automatically, and does not infer any terrain/pool-system root cause from geographic distance alone. The example block ID is illustrative, not an assertion about the user's unseen original.
