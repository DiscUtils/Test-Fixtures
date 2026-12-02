namespace LabFixtures.Orchestrator.Transports;

/// <summary>
/// Picks the transport (--transport; default ssh). A new transport is an <see cref="ILabTransport"/> plus one entry in
/// <see cref="Registry"/>: its name, and how it is made from the command line and a target.
/// </summary>
public sealed class TransportFactory
{
    /// <summary>The transports by name: each reads its own options from the command line and returns a factory for targets.</summary>
    private static readonly Dictionary<string, Func<Cli.ArgReader, Func<LabTarget, ILabTransport>>> Registry = new(StringComparer.OrdinalIgnoreCase)
    {
        ["ssh"] = args =>
        {
            var settings = SshSettings.From(args);
            return target => new SshTransport(target, settings);
        },
    };

    private readonly Func<LabTarget, ILabTransport> _create;

    private TransportFactory(Func<LabTarget, ILabTransport> create) => _create = create;

    public static IReadOnlyCollection<string> Kinds => Registry.Keys;

    public static TransportFactory From(Cli.ArgReader args)
    {
        var kind = args.Choice("Transport", "ssh", [.. Registry.Keys]);
        return new TransportFactory(Registry[kind](args));
    }

    public ILabTransport Create(LabTarget target) => _create(target);
}
