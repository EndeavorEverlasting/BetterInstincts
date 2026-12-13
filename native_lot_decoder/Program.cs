// BetterInstincts — independent, source-only .NET architecture decoder prototype.
// No Sims save mutation, game input, profile scanning or network requests.
// Uses MIT-licensed LlamaLogic.Architecture 1.0.0, external NuGet dependency.
using System.Security.Cryptography;
using System.Text.Json;
using LlamaLogic.Architecture;

static int Deny(string code)
{
    Console.Error.WriteLine(code);
    return 2;
}

if (args.Length != 1)
    return Deny("USAGE_EXPLICIT_BLUEPRINT_REQUIRED");

try
{
    byte[] source;
    if (args[0] == "-")
    {
        // Safe streaming mode for explicitly selected ZIP component: no
        // extraction into a game, user or repository directory.
        using var stdin = Console.OpenStandardInput();
        using var buffer = new MemoryStream();
        byte[] chunk = new byte[64 * 1024];
        int count;
        while ((count = stdin.Read(chunk, 0, chunk.Length)) > 0)
        {
            if (buffer.Length + count > 64L * 1024 * 1024)
                return Deny("BLUEPRINT_STDIN_BUDGET");
            buffer.Write(chunk, 0, count);
        }
        source = buffer.ToArray();
        if (source.Length < 12)
            return Deny("BLUEPRINT_STDIN_TOO_SMALL");
    }
    else
    {
        var input = Path.GetFullPath(args[0]);
        if (!String.Equals(Path.GetExtension(input), ".blueprint", StringComparison.OrdinalIgnoreCase))
            return Deny("BLUEPRINT_EXTENSION_REQUIRED");
        var file = new FileInfo(input);
        if (!file.Exists || (file.Attributes & FileAttributes.ReparsePoint) != 0)
            return Deny("BLUEPRINT_FILE_UNSAFE");
        if (file.Length < 12 || file.Length > 64L * 1024 * 1024)
            return Deny("BLUEPRINT_SIZE_LIMIT");
        source = File.ReadAllBytes(input);
        if (source.LongLength != file.Length)
            return Deny("BLUEPRINT_CHANGED_DURING_READ");
    }

    var sourceSha = Convert.ToHexString(SHA256.HashData(source)).ToLowerInvariant();
    var blueprint = Blueprint.Decode(source.AsMemory());
    var architecture = blueprint.Architecture;
    var size = architecture?.LotSize;
    if (size == null || !size.HasDimensions || size.SizeX == 0 || size.SizeZ == 0)
        return Deny("BLUEPRINT_LOT_DIMENSIONS_UNAVAILABLE");

    var blocks = architecture?.WallBlocks?.Blocks;
    if (blocks == null)
        return Deny("BLUEPRINT_WALL_BLOCKS_UNAVAILABLE");
    if (blocks.Count > 10_000)
        return Deny("BLUEPRINT_BLOCK_COUNT_LIMIT");

    var countSegments = 0;
    var report = blocks.Select(block =>
    {
        if (block.Loops.Count > 64)
            throw new InvalidDataException("BLUEPRINT_LOOP_COUNT_LIMIT");
        return new
        {
            id = (int)block.Id,
            kind = block.BlockType.ToString().ToUpperInvariant(),
            level = (int)block.Level,
            has_floor = block.HasFloor,
            base_elevation = block.BaseElevation,
            floor_height_offset = block.FloorHeightOffset,
            plex_id = (int)block.PlexId,
            loops = block.Loops.Select(loop =>
            {
                if (loop.Segments.Count > 1024)
                    throw new InvalidDataException("BLUEPRINT_SEGMENT_LIMIT");
                countSegments += loop.Segments.Count;
                if (countSegments > 100_000)
                    throw new InvalidDataException("BLUEPRINT_TOTAL_SEGMENT_LIMIT");
                return loop.Segments.Select(seg => new
                {
                    x = (int)seg.X,
                    z = (int)seg.Z,
                    kind = seg.Kind.ToString().ToUpperInvariant(),
                    foundation_product_id = seg.FoundationProductId
                }).ToArray();
            }).ToArray()
        };
    }).ToArray();

    var result = new
    {
        schema = "betterinstincts.native-lot-architecture/v1",
        source_sha256 = sourceSha,
        parser = "LlamaLogic.Architecture/1.0.0",
        lot_size = new { x = (int)size.SizeX, z = (int)size.SizeZ },
        level_count = (int)size.LevelCount,
        block_count = report.Length,
        pool_block_count = report.Count(b => b.kind == "POOL"),
        blocks = report,
        geometry_state = "THIRD_PARTY_BLUEPRINT_DECODE_UNVALIDATED_AGAINST_USER_LOT",
        mutates_game = false,
        gameplay_certified = false,
        proof_ceiling = "DECODED_ARCHITECTURE_NOT_ENGINE_CONFIGURATION_OR_GAMEPLAY_CERT"
    };
    var json = JsonSerializer.Serialize(result);
    if (json.Length > 2_000_000)
        return Deny("BLUEPRINT_REPORT_OUTPUT_LIMIT");
    Console.WriteLine(json);
    return 0;
}
catch (Exception)
{
    // Catch all dependency/format exceptions; never echo user paths or
    // personal lot names in logs. Exit without creating output files.
    return Deny("BLUEPRINT_DECODE_FAILED_OR_UNSUPPORTED_LAYOUT");
}
