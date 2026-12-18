using System.Globalization;
using System.Text.Json.Nodes;
using System.Text.RegularExpressions;
using LabFixtures.Images;
using LabFixtures.Orchestrator.Transports;

namespace LabFixtures.Orchestrator;

/// <summary>
/// Builds a dataset from its recipe on the lab VMs, the VMs in parallel (Build-Dataset.ps1 and Build-DatasetEntry.ps1 of the PowerShell
/// era). Each VM's entries form a queue, built one after the other; the queues of all VMs run at the same time. Entries marked "slow" get
/// a queue of their own on their VM. Upgrade entries ("source") need two VMs and run last. An entry whose manifest already exists in the
/// destination is skipped. Each entry's output goes to logs\&lt;name&gt;.log; failed entries are listed at the end and the others are kept.
/// Finally the dataset's manifest.json is written (not when an entry failed).
/// </summary>
public sealed class DatasetBuilder(Recipe recipe, string dest, TransportFactory transports, string? generatorFolder)
{
    private sealed record Outcome(string Name, bool Ok, string Message);

    public static Dictionary<string, List<RecipeImage>> Lanes(IEnumerable<RecipeImage> images)
    {
        var lanes = new Dictionary<string, List<RecipeImage>>(StringComparer.OrdinalIgnoreCase);
        foreach (var image in images.Where(i => i.Source is null))
        {
            var lane = image.Slow ? $"{image.Host}/{image.Name}" : image.Host;
            if (!lanes.TryGetValue(lane, out var list))
            {
                lanes[lane] = list = [];
            }

            list.Add(image);
        }

        return lanes;
    }

    public static IEnumerable<RecipeImage> Select(Recipe recipe, IReadOnlyList<string> only)
    {
        var patterns = (only.Count > 0 ? only : ["*"]).Select(p => new Regex("^" + Regex.Escape(p).Replace(@"\*", ".*").Replace(@"\?", ".") + "$", RegexOptions.IgnoreCase)).ToList();
        return recipe.Images.Where(i => patterns.Any(p => p.IsMatch(i.Name)));
    }

    /// <summary>The queues, as Build-Dataset.ps1 -List printed them.</summary>
    public static void List(Recipe recipe, IReadOnlyList<string> only)
    {
        var images = Select(recipe, only).ToList();
        Console.WriteLine($"recipe {Path.GetFileName(recipe.Path)}: generator {recipe.Generator}");
        foreach (var (lane, entries) in Lanes(images))
        {
            Console.WriteLine($"== queue {lane}");
            foreach (var image in entries)
            {
                var flags = string.Join(',', new[] { image.System ? "system" : null, image.CutOff ? "cut-off" : null, image.Readback ? "readback" : null }.Where(f => f is not null));
                Console.WriteLine(string.Format(CultureInfo.InvariantCulture, "   {0,-34} {1,-22} {2,-26} {3}", image.Name, image.Scenario, string.Join(' ', image.Args?.Where(a => a is not null) ?? []), flags));
            }
        }

        var upgrades = images.Where(i => i.Source is not null).ToList();
        if (upgrades.Count > 0)
        {
            Console.WriteLine("== afterwards (two VMs each)");
            foreach (var image in upgrades)
            {
                Console.WriteLine($"   {image.Name}");
            }
        }
    }

    public int Build(IReadOnlyList<string> only, bool writeManifest)
    {
        var images = Select(recipe, only).ToList();
        var lanes = Lanes(images);
        var upgrades = images.Where(i => i.Source is not null).ToList();
        foreach (var folder in new[] { dest, Path.Combine(dest, "unused"), Path.Combine(dest, "logs") })
        {
            Directory.CreateDirectory(folder);
        }

        Console.WriteLine($"{lanes.Count} queues in parallel, then {upgrades.Count} upgrade(s); logs in {Path.Combine(dest, "logs")}");
        var tasks = lanes.Select(lane => Task.Run(() => RunQueue(lane.Key, lane.Value))).ToList();
        var results = Task.WhenAll(tasks).GetAwaiter().GetResult().SelectMany(r => r).ToList();
        if (upgrades.Count > 0)
        {
            results.AddRange(RunQueue("upgrades", upgrades));
        }

        var failed = results.Where(r => !r.Ok).ToList();
        Console.WriteLine($"{results.Count - failed.Count} of {results.Count} entries done.");
        if (failed.Count > 0)
        {
            foreach (var failure in failed)
            {
                Console.WriteLine($"FAILED {failure.Name}: {failure.Message.Split('\n')[0]}");
            }

            Console.WriteLine("Fix and run again: built entries are skipped. manifest.json was not written.");
            return 1;
        }

        if (writeManifest)
        {
            DatasetManifest.Write(dest, null);
        }

        return 0;
    }

    private List<Outcome> RunQueue(string lane, IEnumerable<RecipeImage> images)
    {
        var results = new List<Outcome>();
        foreach (var image in images)
        {
            if (File.Exists(Path.Combine(dest, $"{image.Name}.manifest.json")))
            {
                Console.WriteLine($"[{lane}] skip {image.Name} (built)");
                results.Add(new Outcome(image.Name, true, "built before"));
                continue;
            }

            Console.WriteLine($"[{lane}] build {image.Name}");
            var logPath = Path.Combine(dest, "logs", $"{image.Name}.log");
            var lines = new List<string>();
            void Log(string line)
            {
                lock (lines)
                {
                    lines.Add($"{DateTime.Now:HH:mm:ss} {line}");
                }
            }

            var started = DateTime.Now;
            try
            {
                var line = BuildEntry(image, Log);
                Log(line);
                File.WriteAllLines(logPath, lines);
                Console.WriteLine($"[{lane}] {line} in {(int)(DateTime.Now - started).TotalMinutes} min");
                results.Add(new Outcome(image.Name, true, line));
            }
            catch (Exception e)
            {
                Log(e.ToString());
                File.WriteAllLines(logPath, lines);
                Console.WriteLine($"[{lane}] FAILED {image.Name} ({(int)(DateTime.Now - started).TotalMinutes} min): {e.Message.Split('\n')[0]}");
                results.Add(new Outcome(image.Name, false, e.Message));
            }
        }

        return results;
    }

    /// <summary>
    /// One entry: built on its VM (an upgrade's source first, on the source VM), the manifest's Windows build checked against the recipe
    /// (a different driver revision is only warned about), the manifest's notes logged; a cut-off image is read back on the same VM when
    /// the recipe asks for it, stored as a lossless sparse &lt;name&gt;.vhdx, and its .raw moved to unused\. Returns "OK &lt;name&gt; ...".
    /// </summary>
    private string BuildEntry(RecipeImage image, Action<string> log)
    {
        var runner = new FixtureRunner(transports, generatorFolder, log);
        FixtureResult Build(string vmName, string name, string scenario, IReadOnlyList<string> arguments, bool system, string? source)
        {
            var vm = recipe.Vm(vmName);
            return runner.Run(new FixtureRequest(recipe.Generator, new LabTarget(vm.Address ?? vmName, vmName), dest, name, scenario, arguments,
                AsSystem: system, Source: source, ExpectName: vmName, Shell: Shells.RemoteShells.Get(vm.Shell)));
        }

        var arguments = (image.Args ?? []).Where(a => a is not null).Select(a => a!).ToList();
        if (image.CutOff && recipe.CutOffSizeMB is { } cutOff && !arguments.Any(a => Cli.ArgReader.Normalize(a) == "sizemb" && a.StartsWith('-')))
        {
            arguments.AddRange(["-SizeMB", cutOff.ToString(CultureInfo.InvariantCulture)]);
        }

        string? source = null;
        if (image.Source is not null)
        {
            // The source of an upgrade: built on the older VM, kept only until the upgrade has run.
            Build(image.Source.Host, $"{image.Name}-source", image.Source.Scenario, [], false, null);
            source = Path.Combine(dest, $"{image.Name}-source.vhdx");
        }

        FixtureResult result;
        try
        {
            result = Build(image.Host, image.Name, image.Scenario, arguments, image.System, source);
            CheckBuild(image, log);
        }
        finally
        {
            if (source is not null)
            {
                foreach (var file in Directory.EnumerateFiles(dest, $"{image.Name}-source.*"))
                {
                    File.Delete(file);
                }
            }
        }

        if (image.CutOff)
        {
            var raw = Path.Combine(dest, $"{image.Name}.raw");
            if (image.Readback)
            {
                Build(image.Host, $"{image.Name}-readback", "readback", [], false, raw);
            }

            log(Sparse.Convert(raw, Path.Combine(dest, $"{image.Name}.vhdx")));
            File.Move(raw, Path.Combine(dest, "unused", Path.GetFileName(raw)), overwrite: true);
        }

        return $"OK {image.Name} ({result.SizeMB} MB)";
    }

    /// <summary>The manifest records the Windows build and the driver; a different build means a different dataset.</summary>
    private void CheckBuild(RecipeImage image, Action<string> log)
    {
        var vm = recipe.Vm(image.Host);
        var manifest = JsonNode.Parse(File.ReadAllText(Path.Combine(dest, $"{image.Name}.manifest.json")))!;
        var os = manifest["os"]?.GetValue<string>() ?? "";
        if (!Regex.IsMatch(os, $@"build {vm.Build}\b"))
        {
            throw new InvalidDataException($"{image.Name} was built on '{os}', but the recipe's {image.Host} is build {vm.Build}.");
        }

        var driver = manifest["refsDriver"]?.GetValue<string>() ?? manifest["ntfsDriver"]?.GetValue<string>()
            ?? manifest["spaceportDriver"]?.GetValue<string>();
        if (vm.Driver is not null && driver?.StartsWith(vm.Driver, StringComparison.OrdinalIgnoreCase) != true)
        {
            log($"WARNING: {image.Name}: driver {driver}, the recipe's dataset used {vm.Driver}.");
            Console.WriteLine($"WARNING: {image.Name}: driver {driver}, the recipe's dataset used {vm.Driver}.");
        }

        foreach (var note in manifest["notes"]?.AsArray() ?? [])
        {
            if (note?.GetValue<string>() is { Length: > 0 } text)
            {
                log($"note: {text}");
            }
        }
    }
}

/// <summary>ConvertTo-SparseVhdx.ps1: a raw image as a lossless sparse VHDX, with &lt;name&gt;.json describing it.</summary>
public static class Sparse
{
    public static string Convert(string image, string output)
    {
        var source = new FileInfo(image);
        if (File.Exists(output))
        {
            throw new IOException($"{output} exists; remove it first.");
        }

        Directory.CreateDirectory(Path.GetDirectoryName(Path.GetFullPath(output))!);
        var blocks = SparseVhdx.Write(source.FullName, output);
        var extract = new FileInfo(output);
        var info = new JsonObject
        {
            ["source"] = source.Name,
            ["sourceLength"] = source.Length,
            ["sourceModified"] = source.LastWriteTimeUtc.ToString("o", CultureInfo.InvariantCulture),
            ["blockSize"] = 1 << 20,
            ["blocks"] = blocks.Count,
            ["vhdxLength"] = extract.Length,
            ["vhdxSha256"] = Content.Seeded.FileSha(output),
        };
        Content.JsonFiles.Write(Path.ChangeExtension(output, ".json"), info);
        return string.Format(CultureInfo.InvariantCulture, "{0}: {1} block(s) of 1 MiB, VHDX {2:N1} MB (source {3:N0} MB)", source.Name, blocks.Count, extract.Length / 1048576.0, source.Length / 1048576.0);
    }
}
