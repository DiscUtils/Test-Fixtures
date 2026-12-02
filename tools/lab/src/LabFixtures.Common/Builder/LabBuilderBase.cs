using System.Globalization;
using System.Text.Json.Nodes;
using LabFixtures.Content;
using LabFixtures.Processes;

namespace LabFixtures.Builder;

/// <summary>
/// What every generator has, on any OS: its name and work folder, the steps log, the notes, optional steps, tools and the JSON files.
/// The Windows generators build on LabBuilder (LabFixtures.Common.Windows), which adds the image, the volume and the cut-off copy.
/// </summary>
public abstract class LabBuilderBase
{
    protected LabBuilderBase(string name, string workDir)
    {
        Name = name;
        WorkDir = workDir.TrimEnd('\\', '/');
        Directory.CreateDirectory(WorkDir);
        StepsPath = Path.Combine(WorkDir, Name + ".steps.log");
    }

    public string Name { get; }

    public string WorkDir { get; }

    /// <summary>Progress goes to &lt;Name&gt;.steps.log, so a run can be followed from another session.</summary>
    public string StepsPath { get; }

    /// <summary>Steps the OS refused, and other remarks; the manifest's "notes".</summary>
    public List<string> Notes { get; } = [];

    public void Step(string text) =>
        File.AppendAllText(StepsPath, $"{DateTime.Now.ToString("HH:mm:ss", CultureInfo.InvariantCulture)} {text}{Environment.NewLine}");

    /// <summary>
    /// Runs a step that an OS version, cluster size or missing privilege may refuse; a failure is recorded in the notes instead of ending
    /// the build.
    /// </summary>
    public bool Optional(string what, Action action)
    {
        try
        {
            action();
            return true;
        }
        catch (Exception e) when (e is not OutOfMemoryException)
        {
            Notes.Add($"{what} failed: {e.Message.Trim()}");
            return false;
        }
    }

    /// <summary>Runs a tool; a non-zero exit code throws (with its output).</summary>
    public static string Tool(string exe, params string[] arguments) => ToolRunner.Check(exe, arguments);

    public static void Sleep(int seconds) => Thread.Sleep(TimeSpan.FromSeconds(seconds));

    /// <summary>Writes JSON as the PowerShell builders did (UTF-8 with a byte order mark).</summary>
    public static void WriteJson(string path, JsonNode? node) => JsonFiles.Write(path, node);

    /// <summary>A side file the tests read next to the manifest: &lt;Name&gt;.&lt;suffix&gt;.json.</summary>
    public void WriteSideJson(string suffix, JsonNode value) => WriteJson(Path.Combine(WorkDir, $"{Name}.{suffix}.json"), value);

    public static JsonArray JsonList(IEnumerable<JsonNode?> items) => new([.. items]);

    public static JsonArray Strings(IEnumerable<string> items) => new([.. items.Select(i => (JsonNode?)JsonValue.Create(i))]);
}
