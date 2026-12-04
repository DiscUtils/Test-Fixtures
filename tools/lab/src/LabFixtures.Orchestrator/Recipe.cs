using System.Text.Json;
using System.Text.Json.Serialization;
using System.Text.RegularExpressions;

namespace LabFixtures.Orchestrator;

/// <summary>A dataset recipe (recipes/ntfs.json, recipes/refs.json): the generator, the VMs and one entry per image.</summary>
public sealed partial class Recipe
{
    [JsonPropertyName("note")] public string? Note { get; init; }

    /// <summary>"ntfs" or "refs" (the PowerShell era's "New-NtfsLabFixture.ps1" is read as "ntfs").</summary>
    [JsonPropertyName("builder")] public string? Builder { get; init; }

    [JsonPropertyName("cutOffSizeMB")] public int? CutOffSizeMB { get; init; }

    [JsonPropertyName("vms")] public Dictionary<string, RecipeVm> Vms { get; init; } = new(StringComparer.OrdinalIgnoreCase);

    [JsonPropertyName("images")] public List<RecipeImage> Images { get; init; } = [];

    [JsonPropertyName("samples")] public JsonElement? Samples { get; init; }

    [JsonIgnore] public string Path { get; private set; } = "";

    [GeneratedRegex(@"^New-(\w+?)LabFixture\.ps1$", RegexOptions.IgnoreCase)]
    private static partial Regex LegacyBuilder();

    public string Generator =>
        Builder is null ? throw new InvalidDataException($"The recipe {Path} names no builder.")
        : LegacyBuilder().Match(Builder) is { Success: true } legacy ? legacy.Groups[1].Value.ToLowerInvariant()
        : Builder.ToLowerInvariant();

    /// <summary>A recipe by path, or by name in tools/lab/recipes.</summary>
    public static Recipe Load(string recipe)
    {
        var path = File.Exists(recipe) ? recipe : System.IO.Path.Combine(LabPaths.ToolsRoot, "recipes", recipe + ".json");
        var loaded = JsonSerializer.Deserialize<Recipe>(File.ReadAllText(path), new JsonSerializerOptions { ReadCommentHandling = JsonCommentHandling.Skip })
            ?? throw new InvalidDataException($"{path} is empty.");
        loaded.Path = System.IO.Path.GetFullPath(path);
        return loaded;
    }

    public RecipeVm Vm(string name) =>
        Vms.TryGetValue(name, out var vm) ? vm : throw new InvalidDataException($"The recipe has no VM named {name}.");

    public RecipeImage Image(string name) =>
        Images.FirstOrDefault(i => i.Name.Equals(name, StringComparison.OrdinalIgnoreCase)) ?? throw new InvalidDataException($"The recipe has no image named {name}.");
}

public sealed class RecipeVm
{
    [JsonPropertyName("os")] public string? Os { get; init; }

    [JsonPropertyName("build")] public int Build { get; init; }

    [JsonPropertyName("refs")] public string? ReFs { get; init; }

    /// <summary>The driver version the dataset was built with (checked with a warning).</summary>
    [JsonPropertyName("driver")] public string? Driver { get; init; }

    /// <summary>An address to use instead of the VM's name.</summary>
    [JsonPropertyName("address")] public string? Address { get; init; }

    /// <summary>The VM's shell ("cmd", the default, or "sh"): its commands, paths and the generators' runtime.</summary>
    [JsonPropertyName("shell")] public string? Shell { get; init; }
}

public sealed class RecipeImage
{
    [JsonPropertyName("name")] public string Name { get; init; } = "";

    [JsonPropertyName("host")] public string Host { get; init; } = "";

    [JsonPropertyName("scenario")] public string Scenario { get; init; } = "";

    /// <summary>Generator options, in either spelling (the PowerShell era's "-ClusterSize", "65536" is fine).</summary>
    [JsonPropertyName("args")] public List<string?>? Args { get; init; }

    /// <summary>The generator runs as LocalSystem (needed for EFS).</summary>
    [JsonPropertyName("system")] public bool System { get; init; }

    /// <summary>A queue of its own on its VM.</summary>
    [JsonPropertyName("slow")] public bool Slow { get; init; }

    [JsonPropertyName("cutOff")] public bool CutOff { get; init; }

    [JsonPropertyName("readback")] public bool Readback { get; init; }

    /// <summary>An upgrade: the source image, built on another VM first.</summary>
    [JsonPropertyName("source")] public RecipeSource? Source { get; init; }
}

public sealed class RecipeSource
{
    [JsonPropertyName("host")] public string Host { get; init; } = "";

    [JsonPropertyName("scenario")] public string Scenario { get; init; } = "";
}
