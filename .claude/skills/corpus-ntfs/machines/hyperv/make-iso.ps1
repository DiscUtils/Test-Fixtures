<# Writes the files of one folder to an ISO image, with the disc writing service of Windows. No administrator needed. #>
param([Parameter(Mandatory)][string]$Source, [Parameter(Mandatory)][string]$Target, [string]$Label = 'CORPUS')
$ErrorActionPreference = 'Stop'
if (Test-Path $Target) { Remove-Item $Target }
Add-Type -TypeDefinition @'
using System; using System.IO; using System.Runtime.InteropServices; using System.Runtime.InteropServices.ComTypes;
public static class CorpusIso {
    public static void Save(object image, string path) {
        var s = (IStream)image; var b = new byte[65536]; var n = Marshal.AllocHGlobal(4);
        try { using (var f = File.Create(path)) while (true) { s.Read(b, b.Length, n); int k = Marshal.ReadInt32(n); if (k == 0) break; f.Write(b, 0, k); } }
        finally { Marshal.FreeHGlobal(n); }
    }
}
'@
$fs = New-Object -ComObject IMAPI2FS.MsftFileSystemImage
$fs.FileSystemsToCreate = 3      # ISO 9660 and Joliet
$fs.VolumeName = $Label
$fs.Root.AddTree((Resolve-Path $Source).Path, $false)
[CorpusIso]::Save($fs.CreateResultImage().ImageStream, $Target)
