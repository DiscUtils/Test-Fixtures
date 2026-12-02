#Requires -Version 5.1
#Requires -RunAsAdministrator
[CmdletBinding()]
param(
    [Parameter(Mandatory)][string]$SourceObservation,
    [Parameter(Mandatory)][string]$OutputDirectory,
    [string]$Inspector = (Join-Path $PSScriptRoot 'probe\MirrorInspect.dll'),
    [ValidateRange(1,1000)][int]$MaxFillerMiB = 1000,
    [ValidateRange(1,1024)][int]$MaxFiles = 512,
    [ValidateRange(1,600)][int]$MaxSeconds = 300,
    [ValidateRange(1,3)][int]$MaxCheckpoints = 3,
    [ValidateRange(1168,3584)][int]$MaxTempMiB = 3584
)
$ErrorActionPreference = 'Stop'
Set-StrictMode -Version 3

function Read-F19Receipt($Path) { Get-Content -LiteralPath $Path -Raw | ConvertFrom-Json }

function Read-F19PressureCheckpoint($Receipt, $OutputPath) {
    $meta = Read-F19Receipt $Receipt
    $guest = $meta.guest
    $image = Join-Path (Split-Path -Parent $Receipt) $meta.image
    if ($meta.image -ne "$($meta.observationId).vhdx" -or [IO.Path]::GetFileName($meta.image) -ne $meta.image -or
        (Get-Item -LiteralPath $image).Length -ne $meta.imageLength -or
        (Get-FileHash -LiteralPath $image -Algorithm SHA256).Hash -ne $meta.imageSha256) { throw 'Image length, name or hash mismatch.' }
    $json = (& dotnet $Inspector $image --pressure) -join [Environment]::NewLine
    if ($LASTEXITCODE -ne 0) { throw 'Offline inspection failed. Preserve the checkpoint.' }
    [IO.File]::WriteAllText($OutputPath, $json)
    $v = $json | ConvertFrom-Json
    if ($guest.status -ne 'success' -or -not $guest.cleanDismount -or $guest.dirtyBefore -ne 0 -or $guest.dirtyBeforeDismount -ne 0 -or
        $guest.windows.BuildNumber -ne '26100' -or $guest.windowsUpdateRevision -ne 33822 -or
        $guest.ntfsDriver -ne '10.0.26100.1 (WinBuild.160101.0800)' -or
        $guest.partitionGuid -ne '{49fbb73e-f598-4fa5-9c9a-fbc93cc848a3}' -or
        $v.volumeSerial -ne '0x9C7011B47011965C' -or $guest.volumeSerial -ne $v.volumeSerial -or
        $v.diskBytes -ne 1GB -or $v.LogicalSectorSize -ne 512 -or $v.PhysicalSectorSize -ne 4096 -or
        $v.SectorSize -ne 512 -or $v.ClusterSize -ne 65536 -or $v.recordSize -ne 1024 -or $v.indexBlockSize -ne 4096 -or
        $v.allocated -ne 65536 -or $v.logical -ne 65536 -or $v.initialized -ne 65536 -or
        $v.records.Count -ne 64 -or $v.pressure.primaryAllocated.Count -ne 64 -or ($v.volumeFlags -band 1) -or
        $v.journalStatus -notin @('Clean','NothingToReplay')) { throw 'Checkpoint identity, geometry or journal mismatch.' }
    for ($i=0; $i -lt 64; $i++) {
        $r = $v.records[$i]
        if ($r.slot -ne $i -or $v.pressure.primaryAllocated[$i] -ne (($r.primary.flags -band 1) -eq 1)) {
            throw "Primary bitmap/FILE disagreement at $i."
        }
    }
    $v
}

function Confirm-F19Resident($View, $Target, [string]$Digest) {
    if ($Target.slot -notin (16..23) -or $Target.leaf -notmatch '^f19-p-[0-9]{4}\.bin$') { throw 'Invalid target.' }
    $r = $View.records[$Target.slot].primary
    $expectedId = '0000000000000000{0:X4}{1:X12}' -f [int]$r.sequence, [long]$Target.slot
    $data = @($r.attributes | Where-Object { $_.type -eq 128 -and $_.name -eq '' })
    if ($r.state -ne 'in use' -or -not $View.pressure.primaryAllocated[$Target.slot] -or
        $Target.fileId -ne $expectedId -or $r.sequence -ne $Target.sequence -or $r.names -notcontains $Target.leaf -or
        ($r.flags -band 2) -or $r.baseRef -ne '0x0000000000000000' -or $data.Count -ne 1 -or
        -not $data[0].resident -or $data[0].valueSha256 -ne $Digest) { throw 'Offline target ID, name, allocation or resident payload mismatch.' }
}

function Get-F19BudgetStop([int]$Count) {
    if (Test-F19Deadline $limits) { return 'time-budget' }
    if ($run.stages.Count + $Count -gt $MaxCheckpoints) { return 'checkpoint-budget' }
    $used = (Get-ChildItem -LiteralPath $dir -File | Measure-Object -Property Length -Sum).Sum
    $need = [long]$Count * 1168MB
    if ($used + $need -gt [long]$MaxTempMiB * 1MB -or $volume.AvailableFreeSpace -lt $need) { return 'temporary-space-budget' }
}

function New-F19PressureCheckpoint($Stage, $Parent) {
    $argsForStage = @{ OutputDirectory=$dir; Workload=$Stage; SourceObservation=$Parent; InitializedSlots=64; PressureLimits=$limits }
    $receipt = & (Join-Path $PSScriptRoot 'New-NtfsTestDisks.ps1') @argsForStage
    $meta = Read-F19Receipt $receipt
    $parentMeta = Read-F19Receipt $Parent
    if ($meta.sourceObservationId -ne $parentMeta.observationId -or $meta.sourceSha256 -ne $parentMeta.imageSha256 -or
        $meta.guest.stage -ne $Stage) { throw 'Checkpoint source mismatch.' }
    $run.stages.Add($meta.observationId)
    $view = Read-F19PressureCheckpoint $receipt (Join-Path $dir "$($meta.observationId).inspect.json")
    if ((Get-ChildItem -LiteralPath $dir -File | Measure-Object Length -Sum).Sum -gt [long]$MaxTempMiB * 1MB) {
        throw 'Checkpoint exceeded temporary-space budget.'
    }
    Write-Host "$Stage  $($meta.image)  journal=$($view.journalStatus)  MFT=$($view.pressure.mftLength)"
    [pscustomobject]@{ receipt=$receipt; meta=$meta; view=$view }
}

. (Join-Path $PSScriptRoot 'Invoke-F19PressureWorkload.ps1')
$Inspector = (Get-Item -LiteralPath $Inspector).FullName
$SourceObservation = (Get-Item -LiteralPath $SourceObservation).FullName
$baseline = Read-F19Receipt $SourceObservation
if ($baseline.observationId -ne 'win-build26100-512e-64k-00-format-0f436ffd81ae4c21865e876b83904069' -or
    $baseline.imageSha256 -ne '95FA6B114622B18E3122E1A2ED98E308BF265661B45E11439D7FBDB0D19CCE39' -or
    $baseline.imageLength -ne 104857600 -or $baseline.guest.stage -ne 'format') { throw 'Expected the reviewed format baseline.' }
$os = Get-CimInstance Win32_OperatingSystem
if ($os.ProductType -eq 1 -or $os.Caption -notmatch 'Server 2025' -or $os.BuildNumber -ne '26100' -or
    (Get-ItemProperty 'HKLM:\SOFTWARE\Microsoft\Windows NT\CurrentVersion' -Name UBR).UBR -ne 33822) { throw 'Expected Server 2025 build 26100.33822.' }
$baseDisk = Get-VHD -Path (Join-Path (Split-Path -Parent $SourceObservation) $baseline.image)
if ($baseDisk.Attached -or $baseDisk.ParentPath -or $baseDisk.VhdType -ne 'Dynamic') { throw 'Detach the standalone baseline.' }
if (Test-Path -LiteralPath $OutputDirectory) { throw 'Use a new local output directory.' }
$dir = (New-Item -ItemType Directory -Path $OutputDirectory).FullName
if ($dir -notmatch '^[A-Za-z]:\\') { throw 'Expected a local evidence drive.' }
# Reject redirected directories so the free-space check covers the volume holding the images.
for ($ancestor = [IO.DirectoryInfo]::new($dir); $ancestor; $ancestor=$ancestor.Parent) {
    if ($ancestor.Attributes -band [IO.FileAttributes]::ReparsePoint) { throw 'Use a local path without redirection.' }
}
$volume = [IO.DriveInfo]::new([IO.Path]::GetPathRoot($dir))
$limits = @{ files=$MaxFiles; fillerMiB=$MaxFillerMiB; seconds=$MaxSeconds; checkpoints=$MaxCheckpoints
    tempMiB=$MaxTempMiB; deadlineTicks=[datetime]::UtcNow.AddSeconds($MaxSeconds).Ticks }
$run = [ordered]@{ baseline=$baseline.observationId; baselineSha256=$baseline.imageSha256; limits=$limits
    stages=[Collections.Generic.List[string]]::new(); stop='failure'; forks='none' }
try {
    $before = Read-F19PressureCheckpoint $SourceObservation (Join-Path $dir 'baseline.inspect.json')
    foreach ($i in 12..23) {
        if ($before.pressure.primaryAllocated[$i] -ne ($i -lt 16) -or -not $before.records[$i].rawEqual) { throw 'Unexpected baseline low FILEs.' }
    }
    $reason = Get-F19BudgetStop 1
    if ($reason) { $run.stop=$reason; return }
    $parent = New-F19PressureCheckpoint 'pressure' $SourceObservation
    $run.stop = $parent.meta.guest.pressure.stop
    $target = $parent.meta.guest.target
    if ($null -eq $target) { return }
    $seedDigest = '49ee2bf93aac3b1fb4117e59095e07abe555c3383b38d608da37680a406096e8'
    Confirm-F19Resident $parent.view $target $seedDigest
    $reason = Get-F19BudgetStop 2
    if ($reason) { $run.forks=$reason; return }
    $control = New-F19PressureCheckpoint 'pressure-control' $parent.receipt
    Confirm-F19Resident $control.view $target $seedDigest
    $reason = Get-F19BudgetStop 1
    if ($reason) { $run.forks=$reason; return }
    $child = New-F19PressureCheckpoint 'pressure-overwrite' $parent.receipt
    if ($child.meta.guest.overwriteStop -ne 'written') { $run.forks=$child.meta.guest.overwriteStop; return }
    if ($child.meta.guest.target.fileId -ne $target.fileId) { throw 'Overwrite changed the full reference.' }
    Confirm-F19Resident $child.view $target 'fa22dfe1da9013b3c1145040acae9089e0c08bc1c1a0719614f4b73add6f6ef5'
    $run.forks='verified-control-and-overwrite'
} catch {
    $run.error=$_.Exception.Message
    throw
} finally {
    [IO.File]::WriteAllText((Join-Path $dir 'pressure-run.json'),($run | ConvertTo-Json -Depth 6))
    Write-Host "Pressure stop=$($run.stop)  children=$($run.forks)  evidence=$dir"
}
