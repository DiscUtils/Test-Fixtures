using System.Globalization;

namespace LabFixtures.Cli;

/// <summary>
/// A small argument reader that takes both the PowerShell spelling of the old builders (<c>-ClusterSize 65536</c>, <c>-Sha256</c>,
/// <c>-Parts a,b</c>) and the usual one (<c>--cluster-size 65536</c>, <c>--sha256</c>): names are compared without dashes, underscores
/// and case. The recipes keep their PowerShell-style "args" unchanged. Everything after a lone <c>--</c> is <see cref="Rest"/>.
/// </summary>
public sealed class ArgReader
{
    private readonly Dictionary<string, List<string>> _values = new(StringComparer.Ordinal);
    private readonly HashSet<string> _flags = new(StringComparer.Ordinal);
    private readonly HashSet<string> _used = new(StringComparer.Ordinal);
    private readonly List<(string Name, string Original)> _seen = [];

    public ArgReader(IEnumerable<string> args, params string[] switches)
    {
        var switchNames = switches.Select(Normalize).ToHashSet(StringComparer.Ordinal);
        var list = args.ToList();
        var positional = new List<string>();
        for (var i = 0; i < list.Count; i++)
        {
            var token = list[i];
            if (token == "--")
            {
                Rest = list.Skip(i + 1).ToList();
                break;
            }

            if (!IsOption(token))
            {
                positional.Add(token);
                continue;
            }

            var body = token.TrimStart('-');
            string? inline = null;
            var colon = body.IndexOfAny([':', '=']);
            if (colon > 0)
            {
                inline = body[(colon + 1)..];
                body = body[..colon];
            }

            var name = Normalize(body);
            _seen.Add((name, token));
            if (switchNames.Contains(name))
            {
                var on = inline is null || inline.TrimStart('$').Equals("true", StringComparison.OrdinalIgnoreCase) || inline == "1";
                if (on)
                {
                    _flags.Add(name);
                }
                else
                {
                    _flags.Remove(name);
                }

                continue;
            }

            if (inline is null)
            {
                if (i + 1 >= list.Count)
                {
                    throw new UsageException($"{token} needs a value.");
                }

                inline = list[++i];
            }

            if (!_values.TryGetValue(name, out var values))
            {
                _values[name] = values = [];
            }

            values.Add(inline);
        }

        Positional = positional;
    }

    public IReadOnlyList<string> Positional { get; }

    public IReadOnlyList<string> Rest { get; } = [];

    public static string Normalize(string name) =>
        name.TrimStart('-').Replace("-", "", StringComparison.Ordinal).Replace("_", "", StringComparison.Ordinal).ToLowerInvariant();

    private static bool IsOption(string token) =>
        token.Length > 1 && token[0] == '-' && !double.TryParse(token, NumberStyles.Float, CultureInfo.InvariantCulture, out _);

    public bool Has(string name)
    {
        var key = Normalize(name);
        _used.Add(key);
        return _values.ContainsKey(key) || _flags.Contains(key);
    }

    public bool Flag(string name)
    {
        var key = Normalize(name);
        _used.Add(key);
        return _flags.Contains(key);
    }

    public string? String(string name, string? fallback = null)
    {
        var key = Normalize(name);
        _used.Add(key);
        return _values.TryGetValue(key, out var values) ? values[^1] : fallback;
    }

    public string Required(string name) => String(name) ?? throw new UsageException($"--{name} is required.");

    /// <summary>Every value given, repeated options and comma-separated lists alike (PowerShell's <c>-Only a,b</c>).</summary>
    public IReadOnlyList<string> List(string name)
    {
        var key = Normalize(name);
        _used.Add(key);
        return _values.TryGetValue(key, out var values)
            ? values.SelectMany(v => v.Split(',', StringSplitOptions.RemoveEmptyEntries | StringSplitOptions.TrimEntries)).ToList()
            : [];
    }

    public int Int(string name, int fallback, IReadOnlyCollection<int>? allowed = null, int? min = null, int? max = null)
    {
        var text = String(name);
        if (text is null)
        {
            return fallback;
        }

        if (!int.TryParse(text, NumberStyles.Integer, CultureInfo.InvariantCulture, out var value))
        {
            throw new UsageException($"--{name}: '{text}' is not a whole number.");
        }

        if (allowed is not null && !allowed.Contains(value))
        {
            throw new UsageException($"--{name}: {value} is not one of {string.Join(", ", allowed)}.");
        }

        if (value < min || value > max)
        {
            throw new UsageException($"--{name}: {value} is outside {min}..{max}.");
        }

        return value;
    }

    public string Choice(string name, string fallback, params string[] allowed)
    {
        var text = String(name) ?? fallback;
        var match = allowed.FirstOrDefault(a => a.Equals(text, StringComparison.OrdinalIgnoreCase));
        return match ?? throw new UsageException($"--{name}: '{text}' is not one of {string.Join(", ", allowed.Select(a => a.Length == 0 ? "''" : a))}.");
    }

    /// <summary>Fails on any option that no reader asked for (a misspelt option must not be ignored silently).</summary>
    public void ThrowOnUnknown()
    {
        var unknown = _seen.Where(s => !_used.Contains(s.Name)).Select(s => s.Original).Distinct().ToList();
        if (unknown.Count > 0)
        {
            throw new UsageException($"Unknown option(s): {string.Join(", ", unknown)}.");
        }
    }
}

public sealed class UsageException(string message) : Exception(message);
