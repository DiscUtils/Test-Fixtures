using System.Collections.Concurrent;
using System.IO.Compression;
using System.Security.Cryptography;
using System.Text.Json.Nodes;
using LabFixtures.Images;
using LabFixtures.Orchestrator.Shells;
using LabFixtures.Orchestrator.Transports;

namespace LabFixtures.Orchestrator;

/// <summary>One build on a VM: what Invoke-LabFixture.ps1 was given, plus the VM's shell.</summary>
public sealed record FixtureRequest(
    string Generator,
    LabTarget Target,
    string Dest,
    string Name,
    string Scenario,
    IReadOnlyList<string> GeneratorArguments,
    string? WorkDir = null,
    string? Source = null,
    bool AsSystem = false,
    string? ExpectName = null,
    IReadOnlyList<string>? Extra = null,
    IRemoteShell? Shell = null);

public sealed record FixtureResult(string Manifest, string? Image, long SizeMB, string? Sha256);

/// <summary>
/// Builds one image on a lab VM with a generator and pulls it off. The generator is copied to the VM once per version (into the shell's
/// tools folder as &lt;generator&gt;-fixture-&lt;hash&gt;), so several builds can run on one VM at once. The image and its manifest are created in
/// the work folder, copied to the destination, checked against the SHA-256 the VM recorded, and deleted from the VM by the generator's
/// cleanup command. Side files the generator writes next to the manifest (&lt;Name&gt;.&lt;suffix&gt;.json) are copied too. A fixed .vhd (the
/// cut-off scenarios) arrives without its 512-byte footer as &lt;Name&gt;.raw. Every command is written by the VM's <see cref="IRemoteShell"/>;
/// nothing but the shell and the generator runs on the VM.
/// </summary>
public sealed class FixtureRunner(TransportFactory transports, string? generatorFolder, Action<string>? log = null)
{
    private static readonly ConcurrentDictionary<string, object> DeployLocks = new(StringComparer.OrdinalIgnoreCase);

    private void Log(string text) => log?.Invoke(text);

    /// <summary>Copies the generator to the VM unless that version is there already; returns its path on the VM.</summary>
    private string Deploy(ILabTransport vm, IRemoteShell shell, string generator)
    {
        var local = LabPaths.Generator(shell.GeneratorFile(generator), shell.Runtime, generatorFolder);
        string hash;
        using (var stream = File.OpenRead(local))
        {
            hash = Convert.ToHexString(SHA256.HashData(stream))[..12].ToLowerInvariant();
        }

        var file = shell.GeneratorFile(generator);
        var extension = Path.GetExtension(file);
        var remote = shell.Join(shell.ToolsFolder, $"{Path.GetFileNameWithoutExtension(file)}-{hash}{extension}");
        lock (DeployLocks.GetOrAdd($"{vm.Target.Target}|{remote}", _ => new object()))
        {
            if (vm.Exec(shell.IfExists(remote)).Lines.Any(l => l.Trim() == "present"))
            {
                return remote;
            }

            Log($"copying {Path.GetFileName(local)} ({new FileInfo(local).Length >> 20} MB) to {vm.Target} as {remote}");
            vm.Exec(shell.MakeDirectory(shell.ToolsFolder));
            var part = $"{remote}.{Guid.NewGuid():N}.part";
            vm.Upload(local, part);
            vm.Exec(shell.InstallExecutable(part, remote));
            return remote;
        }
    }

    public FixtureResult Run(FixtureRequest request)
    {
        var vm = transports.Create(request.Target);
        var shell = request.Shell ?? RemoteShells.Get(null);
        var workDir = request.WorkDir ?? shell.DefaultWorkDir(request.Generator);
        Directory.CreateDirectory(request.Dest);

        if (request.ExpectName is { } expected)
        {
            var hostName = vm.Exec("hostname").Lines.Where(l => l.Trim().Length > 0).LastOrDefault()?.Trim();
            if (!string.Equals(hostName, expected, StringComparison.OrdinalIgnoreCase))
            {
                throw new InvalidOperationException($"{request.Target.Target} is named '{hostName}', not '{expected}'.");
            }
        }

        var exe = Deploy(vm, shell, request.Generator);
        void Remove() => vm.Exec(shell.Run(exe, ["cleanup", "--work-dir", workDir, "--name", request.Name]));

        vm.Exec(shell.MakeDirectory(workDir));
        Remove();
        foreach (var file in request.Extra ?? [])
        {
            vm.Upload(file, shell.Join(workDir, Path.GetFileName(file)));
        }

        var build = new List<string> { "--scenario", request.Scenario, "--name", request.Name, "--work-dir", workDir };
        if (request.Scenario == "readback")
        {
            if (request.Source is null || !File.Exists(request.Source))
            {
                throw new ArgumentException("readback needs a source (a local .raw cut-off copy).");
            }

            // The copies are mostly zeros: gzipped for the trip.
            var gzip = Path.Combine(Path.GetTempPath(), $"{request.Name}.{Guid.NewGuid():N}.raw.gz");
            try
            {
                using (var reader = File.OpenRead(request.Source))
                using (var gzipFile = File.Create(gzip))
                using (var zip = new GZipStream(gzipFile, CompressionLevel.Fastest))
                {
                    reader.CopyTo(zip, 4 << 20);
                }

                vm.Upload(gzip, shell.Join(workDir, $"{request.Name}.raw.gz"));
            }
            finally
            {
                File.Delete(gzip);
            }

            build.AddRange(["--source", $"{request.Name}.raw.gz"]);
        }
        else if (request.Source is not null)
        {
            // An upgrade: the source image under the entry's name, where the generator mounts it.
            vm.Upload(request.Source, shell.Join(workDir, request.Name + Path.GetExtension(request.Source)));
            build.AddRange(["--source", Path.GetFileName(request.Source)]);
        }

        build.AddRange(request.GeneratorArguments);
        var command = request.AsSystem
            ? shell.Run(exe, ["as-system", "--work-dir", workDir, "--name", request.Name, "--", .. build])
            : shell.Run(exe, ["build", .. build]);
        Log($"{vm.Target}: {command}");
        var output = vm.Exec(command).Lines;

        var done = output.Where(l => l.StartsWith("DONE ", StringComparison.Ordinal)).ToList();
        if (done.Count == 0)
        {
            var tail = output.Where(l => l.Trim().Length > 0).TakeLast(6);
            var steps = vm.Exec(shell.Print(shell.Join(workDir, $"{request.Name}.steps.log"))).Lines.TakeLast(4);
            Remove();
            throw new InvalidOperationException($"The generator did not finish on {vm.Target}:\n{string.Join('\n', tail)}\n--- steps log\n{string.Join('\n', steps)}");
        }

        var parts = done[^1].Split(' ', StringSplitOptions.RemoveEmptyEntries);
        var imageName = LabPaths.Leaf(parts[1]);
        var manifestName = LabPaths.Leaf(parts[2]);
        var manifestPath = Path.Combine(request.Dest, manifestName);
        vm.Download(shell.Join(workDir, manifestName), manifestPath);

        // Side files the tests read (<Name>.ea.json, <Name>.dirtydata.json, ...): every <Name>.*.json but the manifest.
        var sides = vm.Exec(shell.List(workDir, $"{request.Name}.*.json")).Lines
            .Select(l => l.Trim())
            .Where(l => l.StartsWith(request.Name + ".", StringComparison.OrdinalIgnoreCase) && l.EndsWith(".json", StringComparison.OrdinalIgnoreCase) && !l.Equals(manifestName, StringComparison.OrdinalIgnoreCase))
            .ToList();
        foreach (var side in sides)
        {
            var local = Path.Combine(request.Dest, side);
            vm.Download(shell.Join(workDir, side), local);
            if (new FileInfo(local).Length == 0)
            {
                Remove();
                throw new InvalidOperationException($"Side file {side} came back empty.");
            }
        }

        if (request.Scenario == "readback")
        {
            // Only the manifest is wanted; the replayed image is deleted on the VM.
            Remove();
            return new FixtureResult(manifestPath, null, 0, null);
        }

        var imagePath = Path.Combine(request.Dest, imageName);
        vm.Download(shell.Join(workDir, imageName), imagePath);

        // A fixture of several images (the members of a Storage Spaces pool) lists them all in "images"; the first is the image above.
        var members = (JsonNode.Parse(File.ReadAllText(manifestPath))?["images"]?.AsArray() ?? []).Skip(1).ToList();
        foreach (var member in members)
        {
            var file = LabPaths.Leaf(member!["file"]!.GetValue<string>());
            var local = Path.Combine(request.Dest, file);
            vm.Download(shell.Join(workDir, file), local);
            string memberHash;
            using (var stream = File.OpenRead(local))
            {
                memberHash = Convert.ToHexString(SHA256.HashData(stream));
            }

            if (!memberHash.Equals(member["sha256"]?.GetValue<string>(), StringComparison.OrdinalIgnoreCase))
            {
                Remove();
                throw new InvalidDataException($"Hash mismatch for {file}: the VM recorded {member["sha256"]}, the pulled file is {memberHash}.");
            }
        }

        Remove();

        var recorded = (JsonNode.Parse(File.ReadAllText(manifestPath))?["imageSha256"])?.GetValue<string>();
        string actual;
        using (var stream = File.OpenRead(imagePath))
        {
            actual = Convert.ToHexString(SHA256.HashData(stream));
        }

        if (string.IsNullOrEmpty(recorded) || !recorded.Equals(actual, StringComparison.OrdinalIgnoreCase))
        {
            throw new InvalidDataException($"Hash mismatch for {imageName}: the VM recorded {recorded}, the pulled file is {actual}.");
        }

        // The footer of a fixed .vhd is removed after the hash check and the file renamed to .raw (the manifest's hash is of the .vhd as built).
        if (imagePath.EndsWith(".vhd", StringComparison.OrdinalIgnoreCase))
        {
            imagePath = VhdFooter.StripToRaw(imagePath);
        }

        return new FixtureResult(manifestPath, imagePath, (long)Math.Round(new FileInfo(imagePath).Length / 1048576.0), actual);
    }
}
