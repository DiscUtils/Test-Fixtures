using System.Text;
using LabFixtures.Cli;
using LabFixtures.Orchestrator;
using LabFixtures.Orchestrator.Shells;
using LabFixtures.Orchestrator.Transports;

const string usage = """
    lab-orchestrator: builds the NTFS and ReFS test datasets on the lab VMs with the generators (ntfs-fixture.exe, refs-fixture.exe)
    and handles the datasets afterwards. Options take --kebab-case or the PowerShell spelling (-Dest).

      build      --recipe ntfs|refs|<file> --dest <dir> [--only <pattern>,...] [--list] [--no-manifest]
                 Every image of the recipe, each VM's queue in parallel; built images (a manifest in --dest) are skipped.
      fixture    --generator ntfs|refs|<name> --target <vm or address> --dest <dir> --name <n> --scenario <s>
                 [--vm-name <recipe name>] [--expect-name <computer name>] [--work-dir <dir on the VM>] [--source <local file>]
                 [--as-system] [--extra <file>,...] [--shell cmd|sh] [-- <generator options>]
                 One image: built on the VM, pulled with its manifest and side files, hash checked, nothing left on the VM.
      exec       --target <vm> [--vm-name <n>] [--shell cmd|sh] (--command "<cmd>" | --script <file>)
                 Runs one command in the VM's shell and prints the output. --script: a local PowerShell script run by Windows
                 PowerShell (cmd), or a local sh script (sh).
      manifest   --path <dataset dir> [--out <file>]           writes the dataset's manifest.json (files and lengths)
      sparse     --image <raw> --out <vhdx>                     a raw image as a lossless sparse VHDX (+ <name>.json)
      archive-export --path <dataset dir> --out <zip>           the dataset as one zip (without unused\ and logs\) + .sha256
      archive-expand --archive <zip> [--dest <dir>]             unpacks into <repository>\dataset\<name> by default
      coverage   --file-system ntfs|refs --repo <DiscUtils checkout> [--root <Test-Fixtures checkout>] [--images a,b] [--framework net10.0]
                 [--filter <test filter>] [--out <csv>]       what each image adds to the reader's coverage

    Transport (build, fixture, exec):
      --transport ssh            the only transport so far (default)
      --shell cmd|sh             the VM's shell for fixture and exec (default cmd; build takes it from the recipe VM's "shell")
      --generators <dir>         the published generators, in <runtime> subfolders or directly (default: generators\ next to this
                                 program, or LAB_GENERATORS)
      SSH login (defaults: lasse, ~\.ssh\refs_lab_ed25519, WIN2025, tools\lab\lab-password.txt, .localdomain, none):
      --user <name> --key <file> --key-hosts <vm>,... --password-file <file> --domain <.suffix|none> --ssh-options "<opts>"
    """;

Console.OutputEncoding = new UTF8Encoding(false);
if (args.Length == 0 || args[0] is "help" or "--help" or "-h" or "-?")
{
    Console.WriteLine(usage);
    return args.Length == 0 ? 2 : 0;
}

var command = args[0].ToLowerInvariant();
var reader = new ArgReader(args.Skip(1), "List", "NoManifest", "AsSystem");
try
{
    switch (command)
    {
        case "build":
        {
            var recipe = Recipe.Load(reader.Required("Recipe"));
            var only = reader.List("Only");
            if (reader.Flag("List"))
            {
                reader.ThrowOnUnknown();
                DatasetBuilder.List(recipe, only);
                return 0;
            }

            var dest = Path.GetFullPath(reader.Required("Dest"));
            var transports = TransportFactory.From(reader);
            var generators = reader.String("Generators");
            var noManifest = reader.Flag("NoManifest");
            reader.ThrowOnUnknown();
            return new DatasetBuilder(recipe, dest, transports, generators).Build(only, !noManifest);
        }

        case "fixture":
        {
            var target = reader.Required("Target");
            var request = new FixtureRequest(
                reader.Required("Generator").ToLowerInvariant(),
                new LabTarget(target, reader.String("VmName") ?? target),
                Path.GetFullPath(reader.Required("Dest")),
                reader.Required("Name"),
                reader.Required("Scenario"),
                reader.Rest,
                reader.String("WorkDir"),
                reader.String("Source") is { } source ? Path.GetFullPath(source) : null,
                reader.Flag("AsSystem"),
                reader.String("ExpectName"),
                reader.List("Extra").Select(Path.GetFullPath).ToList(),
                RemoteShells.Get(reader.String("Shell")));
            var runner = new FixtureRunner(TransportFactory.From(reader), reader.String("Generators"), Console.WriteLine);
            reader.ThrowOnUnknown();
            var result = runner.Run(request);
            Console.WriteLine($"Manifest {result.Manifest}");
            if (result.Image is not null)
            {
                Console.WriteLine($"Image    {result.Image} ({result.SizeMB} MB, SHA-256 {result.Sha256})");
            }

            return 0;
        }

        case "exec":
        {
            var target = reader.Required("Target");
            var vm = TransportFactory.From(reader).Create(new LabTarget(target, reader.String("VmName") ?? target));
            var shell = RemoteShells.Get(reader.String("Shell"));
            var script = reader.String("Script");
            var text = reader.String("Command");
            reader.ThrowOnUnknown();
            if ((script is null) == (text is null))
            {
                throw new UsageException("exec takes --command or --script.");
            }

            if (script is not null && shell is CmdShell)
            {
                // Windows PowerShell on the VM, sent as -EncodedCommand, so nothing needs quoting.
                const string prelude = "$ProgressPreference = 'SilentlyContinue'\ntrap { \"ERROR: $($_.Exception.Message) @ line $($_.InvocationInfo.ScriptLineNumber)\"; exit 1 }\n";
                text = "powershell -NoProfile -ExecutionPolicy Bypass -EncodedCommand " + Convert.ToBase64String(Encoding.Unicode.GetBytes(prelude + File.ReadAllText(script)));
            }
            else if (script is not null)
            {
                text = shell.Run("sh", ["-c", File.ReadAllText(script).Replace("\r\n", "\n", StringComparison.Ordinal)]);
            }

            var result = vm.Exec(text!);
            foreach (var line in result.Lines)
            {
                Console.WriteLine(line);
            }

            return result.ExitCode;
        }

        case "manifest":
        {
            var path = reader.Required("Path");
            var output = reader.String("Out");
            reader.ThrowOnUnknown();
            DatasetManifest.Write(path, output);
            return 0;
        }

        case "sparse":
        {
            var image = reader.Required("Image");
            var output = reader.Required("Out");
            reader.ThrowOnUnknown();
            Console.WriteLine(Sparse.Convert(image, output));
            return 0;
        }

        case "archive-export":
        {
            var path = reader.Required("Path");
            var output = reader.Required("Out");
            reader.ThrowOnUnknown();
            DatasetArchive.Export(path, output);
            return 0;
        }

        case "archive-expand":
        {
            var archive = reader.Required("Archive");
            var dest = reader.String("Dest");
            reader.ThrowOnUnknown();
            DatasetArchive.Expand(archive, dest);
            return 0;
        }

        case "coverage":
        {
            var fileSystem = reader.Choice("FileSystem", "", "ntfs", "refs");
            var repo = reader.Required("Repo");
            var root = reader.String("Root");
            var images = reader.List("Images");
            var framework = reader.String("Framework", "net10.0")!;
            var filter = reader.String("Filter");
            var output = reader.String("Out");
            reader.ThrowOnUnknown();
            return Coverage.Run(fileSystem, repo, root, images, framework, filter, output);
        }

        default:
            Console.Error.WriteLine($"Unknown command {command}.\n\n{usage}");
            return 2;
    }
}
catch (UsageException e)
{
    Console.Error.WriteLine($"{e.Message}\n\n{usage}");
    return 2;
}
catch (Exception e) when (e is IOException or InvalidOperationException or InvalidDataException or NotSupportedException or TransportException or ArgumentException)
{
    Console.Error.WriteLine($"ERROR: {e.Message}");
    return 1;
}
