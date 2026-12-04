using System.Text;
using LabFixtures.Cli;

namespace LabFixtures.Builder;

/// <summary>
/// The command line every generator shares, on any OS:
/// <list type="bullet">
/// <item><c>build</c> (the default): build one image; the last output line is "DONE &lt;image&gt; &lt;manifest&gt;"; a failure prints
/// "ERROR: ..." (also to &lt;Name&gt;.steps.log) and exits with 1.</item>
/// <item><c>help</c>: the usage text.</item>
/// <item>Further commands from <see cref="Definition.Commands"/>. The orchestrator calls <c>cleanup --work-dir D --name N</c> on every
/// generator (delete &lt;N&gt;.* in D and release what they hold); the Windows generators also have <c>as-system</c> (WindowsCommands).</item>
/// </list>
/// </summary>
public static class GeneratorHost
{
    public sealed record Definition(string Tool, string DefaultWorkDir, string Usage, Func<ArgReader, string> Build)
    {
        /// <summary>Further commands by name (cleanup, as-system, the ReFS generator's churn worker).</summary>
        public IReadOnlyDictionary<string, Func<ArgReader, int>> Commands { get; init; } = new Dictionary<string, Func<ArgReader, int>>();

        /// <summary>The build's switches (options without a value).</summary>
        public string[] Switches { get; init; } = [];
    }

    public static int Run(string[] args, Definition definition)
    {
        Console.OutputEncoding = new UTF8Encoding(false);
        var command = args.Length > 0 && !args[0].StartsWith('-') ? args[0].ToLowerInvariant() : "build";
        var rest = command == "build" && (args.Length == 0 || args[0].StartsWith('-')) ? args : args.Skip(1).ToArray();
        try
        {
            switch (command)
            {
                case "build":
                    return Build(rest, definition);
                case "help" or "--help" or "-h" or "-?":
                    Console.WriteLine(definition.Usage);
                    return 0;
                default:
                    if (definition.Commands.TryGetValue(command, out var handler))
                    {
                        return handler(new ArgReader(rest));
                    }

                    Console.Error.WriteLine($"Unknown command {command}.\n\n{definition.Usage}");
                    return 2;
            }
        }
        catch (UsageException e)
        {
            Console.Error.WriteLine($"{e.Message}\n\n{definition.Usage}");
            return 2;
        }
    }

    private static int Build(string[] args, Definition definition)
    {
        var reader = new ArgReader(args, definition.Switches);
        var name = reader.Required("Name");
        var workDir = reader.String("WorkDir", definition.DefaultWorkDir)!;
        var stepsPath = Path.Combine(workDir, name + ".steps.log");
        try
        {
            var done = definition.Build(reader);
            Console.WriteLine(done);
            return 0;
        }
        catch (UsageException)
        {
            throw;
        }
        catch (Exception e)
        {
            var frame = new System.Diagnostics.StackTrace(e, true).GetFrames().FirstOrDefault(f => f.GetFileLineNumber() > 0);
            var where = frame is null ? e.TargetSite?.Name : $"{Path.GetFileName(frame.GetFileName())}:{frame.GetFileLineNumber()}";
            var message = $"ERROR: {e.Message} @ {where}";
            try
            {
                Directory.CreateDirectory(workDir);
                File.AppendAllText(stepsPath, message + Environment.NewLine);
            }
            catch (IOException)
            {
            }

            Console.WriteLine(message);
            Console.Error.WriteLine(e);
            return 1;
        }
    }

    /// <summary>
    /// The usual cleanup: every &lt;N&gt;.* in the work folder deleted, after <paramref name="release"/> (detach an image, unmount a loop
    /// device) has run on it.
    /// </summary>
    public static int Cleanup(ArgReader reader, string defaultWorkDir, Action<string>? release = null)
    {
        var name = reader.Required("Name");
        var workDir = reader.String("WorkDir", defaultWorkDir)!;
        reader.ThrowOnUnknown();
        if (!Directory.Exists(workDir))
        {
            return 0;
        }

        foreach (var file in Directory.EnumerateFiles(workDir, name + ".*"))
        {
            release?.Invoke(file);
            try
            {
                File.SetAttributes(file, FileAttributes.Normal);
                File.Delete(file);
            }
            catch (Exception e) when (e is IOException or UnauthorizedAccessException)
            {
                Console.Error.WriteLine($"{file} not deleted: {e.Message}");
            }
        }

        return 0;
    }
}
