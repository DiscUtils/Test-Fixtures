using System.Text;
using System.Text.Encodings.Web;
using System.Text.Json;
using System.Text.Json.Nodes;

namespace LabFixtures.Content;

/// <summary>JSON files as the PowerShell tools wrote them (indented, UTF-8 with a byte order mark); the readers accept either.</summary>
public static class JsonFiles
{
    public static readonly JsonSerializerOptions Options = new()
    {
        WriteIndented = true,
        Encoder = JavaScriptEncoder.UnsafeRelaxedJsonEscaping,
    };

    public static void Write(string path, JsonNode? node) =>
        File.WriteAllText(path, (node?.ToJsonString(Options) ?? "null") + "\r\n", new UTF8Encoding(true));
}
