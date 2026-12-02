using System.Globalization;
using System.Text;
using System.Text.RegularExpressions;
using System.Xml.Linq;
using LabFixtures.Processes;

namespace LabFixtures.Orchestrator;

/// <summary>
/// What each image of a dataset adds to its reader's coverage (Measure-ImageCoverage.ps1): the reader's tests in a DiscUtils checkout run
/// once with every image and once per image with that image left out (&lt;PREFIX&gt;_EXCLUDE_IMAGES, which the tests treat as missing), with
/// the Code Coverage collector in Cobertura format. For every image: the lines and branch outcomes covered only when it is there. An image
/// whose row is 0 and 0 adds nothing; move it (with its manifests) to unused\ and write manifest.json again.
/// </summary>
public static class Coverage
{
    public static int Run(string fileSystem, string repo, string? root, IReadOnlyList<string> images, string framework, string? filter, string? output)
    {
        var (prefix, defaultFilter, package) = fileSystem switch
        {
            "ntfs" => ("NTFS", "FullyQualifiedName~LibraryTests.Ntfs", "DiscUtils.Ntfs"),
            "refs" => ("REFS", "FullyQualifiedName~LibraryTests.ReFs", "DiscUtils.ReFs"),
            _ => throw new ArgumentOutOfRangeException(nameof(fileSystem)),
        };
        filter ??= defaultFilter;
        var project = Path.Combine(repo, "Tests", "LibraryTests", "LibraryTests.csproj");
        if (!File.Exists(project))
        {
            throw new FileNotFoundException($"{project} is missing: --repo is the DiscUtils checkout.");
        }

        // DISCUTILS_DATASET is a Test-Fixtures checkout: the tests read <checkout>\dataset\<provider>.
        root ??= Environment.GetEnvironmentVariable("DISCUTILS_DATASET") ?? LabPaths.RepositoryRoot;
        var datasetFolder = Path.Combine(root, "dataset", fileSystem);
        if (!File.Exists(Path.Combine(datasetFolder, "manifest.json")))
        {
            throw new FileNotFoundException($"No {datasetFolder}\\manifest.json: set DISCUTILS_DATASET (or --root) to a Test-Fixtures checkout.");
        }

        if (images.Count == 0)
        {
            images = Directory.EnumerateFiles(datasetFolder, "*.manifest.json")
                .Select(Path.GetFileName).Where(n => !n!.EndsWith("-readback.manifest.json", StringComparison.OrdinalIgnoreCase))
                .Select(n => n![..^".manifest.json".Length]).Order(StringComparer.OrdinalIgnoreCase).ToList();
        }

        if (ToolRunner.Run("dotnet", ["build", project, "-f", framework, "-v", "q", "-nologo"], encoding: Encoding.UTF8).ExitCode != 0)
        {
            throw new InvalidOperationException("The test project did not build.");
        }

        HashSet<string> Covered(string exclude)
        {
            var results = Path.Combine(Path.GetTempPath(), "image-coverage-" + Guid.NewGuid().ToString("N"));
            Environment.SetEnvironmentVariable("DISCUTILS_DATASET", root);
            Environment.SetEnvironmentVariable($"{prefix}_EXCLUDE_IMAGES", exclude);
            try
            {
                ToolRunner.Run("dotnet", ["test", project, "-f", framework, "--no-build", "--filter", filter, "--collect", "Code Coverage;Format=Cobertura", "--results-directory", results, "-nologo"], encoding: Encoding.UTF8);
                var file = Directory.Exists(results) ? Directory.EnumerateFiles(results, "*.cobertura.xml", SearchOption.AllDirectories).FirstOrDefault() : null;
                var xml = XDocument.Load(file ?? throw new FileNotFoundException($"No coverage file (exclude '{exclude}')."));
                var points = new HashSet<string>(StringComparer.Ordinal);
                foreach (var cls in xml.Descendants("package").Where(p => (string?)p.Attribute("name") == package).Descendants("class"))
                {
                    foreach (var line in cls.Descendants("line"))
                    {
                        if ((int?)line.Attribute("hits") is null or 0)
                        {
                            continue;
                        }

                        var key = $"{cls.Attribute("filename")?.Value}:{line.Attribute("number")?.Value}";
                        points.Add(key);
                        if (Regex.Match((string?)line.Attribute("condition-coverage") ?? "", @"\((\d+)/\d+\)") is { Success: true } branches)
                        {
                            for (var i = 1; i <= int.Parse(branches.Groups[1].Value, CultureInfo.InvariantCulture); i++)
                            {
                                points.Add($"{key}#{i}");
                            }
                        }
                    }
                }

                return points;
            }
            finally
            {
                Environment.SetEnvironmentVariable($"{prefix}_EXCLUDE_IMAGES", null);
                try { Directory.Delete(results, true); } catch (IOException) { } catch (UnauthorizedAccessException) { }
            }
        }

        Console.WriteLine($"Baseline with all {images.Count} images ...");
        var baseline = Covered("");
        Console.WriteLine($"  {baseline.Count} points of {package} covered");
        var csv = new StringBuilder("\"Image\",\"Lines\",\"Branches\",\"Example\"\r\n");
        foreach (var image in images)
        {
            var covered = Covered($"{image}.vhdx;{image}.raw");
            var lost = baseline.Where(p => !covered.Contains(p)).ToList();
            var lines = lost.Count(p => !p.Contains('#'));
            var branches = lost.Count(p => p.Contains('#'));
            Console.WriteLine(string.Format(CultureInfo.InvariantCulture, "{0,-34} {1,5} lines {2,5} branch outcomes only with it", image, lines, branches));
            csv.Append(CultureInfo.InvariantCulture, $"\"{image}\",\"{lines}\",\"{branches}\",\"{lost.FirstOrDefault()?.Replace("\"", "\"\"", StringComparison.Ordinal)}\"\r\n");
        }

        if (output is not null)
        {
            File.WriteAllText(output, csv.ToString());
        }

        return 0;
    }
}
