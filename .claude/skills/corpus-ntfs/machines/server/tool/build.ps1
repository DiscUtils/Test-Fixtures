<# Builds ntfsref.exe (one file, no runtime needed) into -Out. Needs the .NET 10 SDK and the C++ linker of Visual Studio.
   The Windows calls come from tools/lab on branch main, by Lasse D. and Olof Lagerkvist, at the commit below. #>
param([Parameter(Mandatory)][string]$Out)
$ErrorActionPreference = 'Stop'
$commit = '9bd66b2fb303de1307b99313bb3dcdd8e7b48fb4'
$work = Join-Path $Out 'build'; $lab = Join-Path $work 'lab'
New-Item -ItemType Directory -Force $lab | Out-Null
foreach ($f in 'LabFixtures.Common.Windows/Native/Win32.cs', 'LabFixtures.Common.Windows/Native/FileNative.cs', 'LabFixtures.Ntfs/NtfsNative.cs') {
    $text = & git -C $PSScriptRoot show "${commit}:tools/lab/src/$f"
    if ($LASTEXITCODE) { throw "git has no $f at $commit" }
    [IO.File]::WriteAllLines((Join-Path $lab (Split-Path $f -Leaf)), [string[]]$text)
}
$env:PATH += ";${env:ProgramFiles(x86)}\Microsoft Visual Studio\Installer"      # the linker is found by vswhere.exe
& dotnet publish "$PSScriptRoot\ntfsref.csproj" -c Release -o "$work\publish" --nologo -v quiet "-p:LabSource=$lab" "-p:BaseIntermediateOutputPath=$work\obj\" "-p:OutputPath=$work\bin\"
if ($LASTEXITCODE) { throw 'the build failed' }
Copy-Item "$work\publish\ntfsref.exe" $Out -Force
Get-FileHash "$Out\ntfsref.exe" | ForEach-Object { "$($_.Hash.ToLower())  $($_.Path)" }
