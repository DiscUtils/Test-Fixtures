using System.Runtime.Versioning;
using System.Text;
using LabFixtures.Cli;
using LabFixtures.Processes;
using LabFixtures.Storage;

namespace LabFixtures.Builder;

/// <summary>
/// The generator commands only Windows has:
/// <list type="bullet">
/// <item><c>as-system --work-dir D --name N -- &lt;build options&gt;</c>: the build as LocalSystem through a one-off scheduled task (an SSH
/// logon has no credentials for the user's EFS keys, so cipher /e is refused); prints the build's output.</item>
/// <item><c>cleanup --work-dir D --name N</c>: detaches every attached &lt;N&gt;.vhd(x) and deletes every &lt;N&gt;.* in D.</item>
/// </list>
/// </summary>
[SupportedOSPlatform("windows")]
public static class WindowsCommands
{
    public static Dictionary<string, Func<ArgReader, int>> For(string defaultWorkDir) => new()
    {
        ["as-system"] = reader => AsSystem(reader, defaultWorkDir),
        ["cleanup"] = reader => GeneratorHost.Cleanup(reader, defaultWorkDir, file =>
        {
            if (Path.GetExtension(file) is ".vhd" or ".vhdx")
            {
                VirtualDisk.TryDetach(file);
            }
        }),
    };

    private static string Quote(string argument) =>
        argument.Length == 0 || argument.Any(char.IsWhiteSpace) ? $"\"{argument}\"" : argument;

    private static int AsSystem(ArgReader reader, string defaultWorkDir)
    {
        var name = reader.Required("Name");
        var workDir = reader.String("WorkDir", defaultWorkDir)!.TrimEnd('\\');
        reader.ThrowOnUnknown();
        Directory.CreateDirectory(workDir);
        var exe = Environment.ProcessPath ?? throw new InvalidOperationException("The generator's own path is unknown.");
        var wrapper = Path.Combine(workDir, name + ".run.cmd");
        var output = Path.Combine(workDir, name + ".out.txt");
        var build = string.Join(' ', new[] { Quote(exe), "build" }.Concat(reader.Rest.Select(Quote)));
        File.WriteAllText(wrapper, $"@echo off\r\n{build} > \"{output}\" 2>&1\r\n", Encoding.ASCII);
        var task = "lab-" + name;
        try
        {
            ToolRunner.Check("schtasks.exe", "/Create", "/F", "/TN", task, "/RU", "SYSTEM", "/SC", "ONCE", "/ST", "23:59", "/TR", wrapper);
            ToolRunner.Check("schtasks.exe", "/Run", "/TN", task);
            Thread.Sleep(5000);
            while (ToolRunner.Run("schtasks.exe", ["/Query", "/TN", task, "/FO", "CSV", "/NH"]).Output.Contains("\"Running\"", StringComparison.OrdinalIgnoreCase))
            {
                Thread.Sleep(5000);
            }
        }
        finally
        {
            ToolRunner.Run("schtasks.exe", ["/Delete", "/F", "/TN", task]);
        }

        if (File.Exists(output))
        {
            Console.Write(File.ReadAllText(output));
            File.Delete(output);
        }

        File.Delete(wrapper);
        return 0;
    }
}
