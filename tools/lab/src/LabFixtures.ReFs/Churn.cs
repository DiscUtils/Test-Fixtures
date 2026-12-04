using LabFixtures.Cli;

namespace LabFixtures.ReFs;

/// <summary>
/// The dirtychurn worker ("refs-fixture churn"): several threads create, rename, move and delete directories and write files under
/// &lt;root&gt;c until the stop file exists, writing "operations failures" to the log every second.
/// </summary>
internal static class Churn
{
    private static long _ops, _failed, _next = 1000;
    private static volatile bool _stop;

    public static int Run(ArgReader args)
    {
        var root = args.Required("Root");
        var stopFile = args.Required("Stop");
        var log = args.Required("Log");
        var seed = args.Int("Seed", 1);
        var threads = args.Int("Threads", 8, min: 1);
        args.ThrowOnUnknown();

        var workers = new List<Thread>();
        for (var t = 0; t < threads; t++)
        {
            var s = seed * 1000 + t;
            var thread = new Thread(() => Work(root + "c", s));
            thread.Start();
            workers.Add(thread);
        }

        while (!File.Exists(stopFile))
        {
            Thread.Sleep(1000);
            File.WriteAllText(log, $"{Interlocked.Read(ref _ops)} {Interlocked.Read(ref _failed)}");
        }

        _stop = true;
        foreach (var thread in workers)
        {
            thread.Join();
        }

        File.WriteAllText(log, $"{_ops} {_failed}");
        return 0;
    }

    private static string Name(string prefix) => prefix + Interlocked.Increment(ref _next);

    private static void Work(string top, int seed)
    {
        var rng = new Random(seed);
        string[] dirs = [];
        long mine = 0;
        while (!_stop)
        {
            try
            {
                if (mine++ % 1000 == 0 || dirs.Length == 0)
                {
                    dirs = Directory.GetDirectories(top, "*", SearchOption.AllDirectories);
                }

                var d = dirs.Length == 0 ? top : dirs[rng.Next(dirs.Length)];
                var op = dirs.Length > 600 ? 3 : rng.Next(8);
                byte[] b;
                switch (op)
                {
                    case 0:
                        {
                            var n = Path.Combine(d, Name("n"));
                            Directory.CreateDirectory(n);
                            b = new byte[rng.Next(1, 16384)];
                            rng.NextBytes(b);
                            File.WriteAllBytes(Path.Combine(n, "f.bin"), b);
                            break;
                        }

                    case 1:
                        Directory.Move(d, Path.Combine(Path.GetDirectoryName(d)!, Name("r")));
                        break;
                    case 2:
                        {
                            var t = dirs[rng.Next(dirs.Length)];
                            if (!t.StartsWith(d, StringComparison.Ordinal))
                            {
                                Directory.Move(d, Path.Combine(t, Name("m")));
                            }

                            break;
                        }

                    case 3:
                        if (d != top)
                        {
                            Directory.Delete(d, true);
                        }

                        break;
                    case 4:
                        b = new byte[rng.Next(1, 65536)];
                        rng.NextBytes(b);
                        File.WriteAllBytes(Path.Combine(d, "w" + rng.Next(5) + ".bin"), b);
                        break;
                    case 5:
                        foreach (var f in Directory.GetFiles(d))
                        {
                            using var fs = new FileStream(f, FileMode.Open, FileAccess.ReadWrite);
                            b = new byte[4096];
                            rng.NextBytes(b);
                            fs.Seek(0, SeekOrigin.End);
                            fs.Write(b, 0, b.Length);
                            fs.Flush(true);
                            break;
                        }

                        break;
                    case 6:
                        {
                            var n = Path.Combine(top, Name("t"));
                            for (var k = 0; k < 5; k++)
                            {
                                Directory.CreateDirectory(Path.Combine(n, "s" + k));
                            }

                            break;
                        }

                    case 7:
                        {
                            var files = Directory.GetFiles(d);
                            for (var k = 0; k < files.Length && k < 2; k++)
                            {
                                File.Delete(files[k]);
                            }

                            break;
                        }
                }

                Interlocked.Increment(ref _ops);
            }
            catch (Exception)
            {
                Interlocked.Increment(ref _failed);
                dirs = [];
            }
        }
    }
}
