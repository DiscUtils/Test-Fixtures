# F19 native Windows Server 2025 experiment

Collect seven clean, standalone dynamic VHDX observations on a disposable Server 2025 VM. Use 1 GiB virtual capacity, 512-byte logical sectors, 4096-byte physical sectors and 65,536-byte NTFS clusters. Only one small ordinary file and one small ACL workload file are needed. Allow 8 GiB on each machine for seven fully grown images plus container overhead and small reports. Actual dynamic files should usually consume less. Allow another 1 GiB of temporary Linux space if using the independent checker.

[Verified results from build 26100.33822](results-26100.33822.md) · [Final bounded pressure result](pressure-26100.33822/README.md) · [Native acceptance of the DiscUtils-written specimen](acceptance-0e4a7a30/result.json)

## Run on Server 2025

Use elevated 64-bit Windows PowerShell with the Hyper-V VHD cmdlets, the Storage module and a .NET 10 runtime. Use a local evidence drive separate from the test disk. Keep sibling copies detached. The bundle contains the PowerShell scripts, the small Windows interop source and the framework-dependent MirrorInspect DLL with its runtime files. Copy F19-server2025.zip to C:\Temp and run the following in a fresh session. Choose new directory names on a repeat.

~~~powershell
$ErrorActionPreference = 'Stop'
Expand-Archive -LiteralPath C:\Temp\F19-server2025.zip -DestinationPath C:\F19-tools
Set-Location C:\F19-tools
.\Start-F19Server2025.ps1 -OutputDirectory C:\F19-output
~~~

For a source-based run, copy the five files directly under tools/dataset/ntfs with .ps1 or .cs extensions to the VM. Supply the portable inspector directory from the build described in the NTFS tooling README. Run the same command with -Inspector C:\F19-probe\MirrorInspect.dll. The read-only probe runs after each detach, records NTFS version and index block size, and supplies the measured initialized mirror slot count for seed selection. The complete sequence prints the sealed sidecar path, FILE record size, slot count and journal status for each stage. [Build instructions](../../../../../tools/dataset/ntfs/README.md)

### Checkpoints

| Observation | Independent source | Deliberate operation and verification |
|---|---|---|
| 00-format | New dynamic VHDX | Map the exact mounted VHDX to its disk, confirm blank RAW and empty, create GPT and one basic data partition, quick-format F19TEST. This baseline includes the formatter's first mount, measurements, flush and dismount. |
| 01-control | 00-format | Mount, issue the common measurement queries, flush and dismount. Record incidental changes. |
| 10-root | 00-format | Set the root's last-write time to 2001-02-03 04:05:06 UTC through a directory handle. Check FILE 5's resident standard information offline. |
| 20-security | 00-format | Create f19-acl.bin. Apply 512 distinct DACLs, each derived from the original security descriptor and granting Read to a distinct numeric SID. Inspect changes to the on-record $SDS, $SII and $SDH attributes of FILE 9. |
| 30-seed | 00-format | Exclusively create f19-target.bin with three bytes 11 22 33. Record the full file ID and verify the slot is at least 24 and below the measured limit. Preserve this pre-workload image. |
| 31-seed-control | 30-seed | Repeat the common mount-only operations with the seed file present. |
| 32-ordinary | 30-seed | Verify the full file ID and old bytes, overwrite the three bytes in place with AA BB CC, flush the file and verify readback. Inspect the same live FILE's resident unnamed data attribute. |

All source relationships are provenance links between standalone files. Each work VHDX is a full independent copy. The workflow checks the copied bytes against the source SHA-256 before mounting. Every ordinary checkpoint includes a successful cache flush, basic-volume dismount, disk offline and container detach. The mount-only control includes the same geometry and dirty queries as the other mounts. Keep background software and VM settings consistent and record unusual events or errors separately. [Windows cache flush](https://learn.microsoft.com/en-us/powershell/module/storage/write-volumecache?view=windowsserver2025-ps) · [Dismount behavior](https://learn.microsoft.com/en-us/windows-server/administration/windows-commands/mountvol)

### What to check on Windows

- Confirm the actual Server edition/build, NTFS driver version, measured geometry and dirty flags in each receipt. Confirm the offline serial, FILE and index sizes, NTFS version, mirror lengths and journal status. A clear dirty bit alone is insufficient if replay is pending.
- Confirm seven sealed VHDX/sidecar pairs and seven offline inspection JSONs. Each final stem includes the actual guest build, geometry, stage and a unique job GUID. The image's actual file length and SHA-256 appear in its .mirror.json. Each .job.json and .result.json is a separate working log. Successful result contents are also embedded in the sealed sidecar.
- On failure preserve the job, result, work image and console error. A failed stage is ineligible as a source. Resume with a fresh child of the appropriate sealed parent using New-NtfsTestDisks.ps1. A failure before guest execution can leave only the work image or job. Keep failed attempts outside the seven successful pairs used for analysis.
- Check the target file ID and the seed/ordinary payloads. A successful Set-Acl alone does not demonstrate a changed FILE 9. Leave repairs for a separately identified copy and experiment.

### Individual workloads and externally attached disks

The following example repeats security on a fresh sibling, with more descriptors if the first observation is inconclusive. Use a separate output directory for this repeat.

~~~powershell
$baseline = (Get-ChildItem C:\F19-output\*-00-format-*.mirror.json -ErrorAction Stop).FullName
.\New-NtfsTestDisks.ps1 -OutputDirectory C:\F19-security-repeat -Workload security -SourceObservation $baseline -SecurityCount 2048
~~~

For a VM without local Hyper-V VHD management, prepare and seal on the Hyper-V host. Run the guest stage inside Server 2025. The host can also accept an externally created detached blank dynamic VHDX via -BlankVhdx on the format stage. It copies that file before handing it to the guest. The example uses interactive values for the VM, controller and guest identity so it can be used without editing a script.

~~~powershell
# Hyper-V host, elevated PowerShell. Use an unoccupied SCSI controller slot.
$vm = Read-Host 'Disposable VM name'
$ctl = [int](Read-Host 'SCSI controller number')
$loc = [int](Read-Host 'Unused SCSI controller location')
$j = .\New-NtfsTestDisks.ps1 -OutputDirectory C:\F19-external -Workload format -PrepareExternal
$id = (Get-Content -Raw -LiteralPath $j | ConvertFrom-Json).id
$work = Join-Path (Split-Path -Parent $j) "$id.work.vhdx"
Add-VMHardDiskDrive -VMName $vm -ControllerType SCSI -ControllerNumber $ctl -ControllerLocation $loc -Path $work
~~~

Copy the job JSON and guest scripts to C:\F19-tools on the guest OS drive. Match the VM attachment/controller location to the guest device, using the before/after device inventory, serial, location and capacity. Supply the independently confirmed disk number and unique ID. If this mapping is ambiguous, stop the experiment.

~~~powershell
# Guest
Set-Location C:\F19-tools
Get-Disk | Format-List Number,UniqueId,SerialNumber,Location,Path,Size,LogicalSectorSize,PhysicalSectorSize,PartitionStyle,IsBoot,IsSystem
$guestJob = Read-Host 'Full path to this job JSON on the guest OS drive'
$num = [int](Read-Host 'Verified disposable disk number')
$uid = Read-Host 'Verified unique ID of that exact attached disk'
.\Invoke-NtfsDiskStage.ps1 -JobPath $guestJob -DiskNumber $num -ExpectedUniqueId $uid
~~~

After guest success and verified disk offline, copy the matching .result.json from the guest next to the host job file. Detach the specific work file and seal on its owner host.

~~~powershell
# Hyper-V host, continuing the same session
$drive = @(Get-VMHardDiskDrive -VMName $vm | Where-Object { $_.Path -eq $work })
if ($drive.Count -ne 1) { throw 'Work attachment is ambiguous.' }
Remove-VMHardDiskDrive -VMHardDiskDrive $drive[0]
$format = .\New-NtfsTestDisks.ps1 -SealJob $j
~~~

Inspect the detached baseline with MirrorInspect. Repeat prepare/guest/detach/seal for control, root, security and seed with -SourceObservation $format. Pass -InitializedSlots from the baseline inspection on seed. Run seed-control and ordinary from the sealed seed receipt. Use the same geometry arguments on every stage. Keep the host job and working VHDX names paired throughout. A host VHDX presented with a different physical geometry inside the guest will be refused.

Windows 7 SP1 needs separate qualification of guest disk identification, DiskPart preparation/offlining, volume flush/dismount, PowerShell/.NET versions and file-ID acquisition. Use externally attached disks and run the modern inspector on the host. Native guest VHDX mounting and 4Kn behavior have not been qualified.

## Transfer and inspect on Linux

The verified 26100.33822 run is already present in this directory. For that run start at the dataset export and build commands below. For a new run select a separate destination containing one complete observation family and expose its Windows output directory as a read-only share or removable transfer volume. The following commands assume it is available at /mnt/f19-output. Copy only the sealed observations into the existing provider. Existing filenames are preserved. Run the verifier immediately after transfer to detect omissions, mismatches and unsuitable captures. The provider manifest remains the inventory of previously verified fixtures.

~~~bash
cd /home/olof/src/Test-Fixtures
dest=dataset/ntfs/mft-mirror/windows-server-2025/512e-64k
# For a new capture, set dest to a new run directory before importing.
# rsync -rt --ignore-existing --include='*.vhdx' --include='*.json' --exclude='*' /mnt/f19-output/ "$dest/"
export DISCUTILS_DATASET=/home/olof/src/Test-Fixtures/dataset
work=$(mktemp -d)
src=/home/olof/src/DiscUtils
for project in DiscUtils.Ntfs DiscUtils.Vhdx; do
  dotnet build "$src/Library/$project" -f net10.0 -c Release --no-restore \
    -p:CopyLocalLockFileAssemblies=true -p:OutputPath="$work/lib" || exit 1
done
dotnet build tools/dataset/ntfs/MirrorInspect --artifacts-path "$work/build" -c Release \
  -p:DiscUtilsBin="$work/lib"
probe="$work/build/bin/MirrorInspect/release/MirrorInspect.dll"
tools=tools/dataset/ntfs/MirrorInspect
python3 -B "$tools/analyze_run.py" "$probe" "$dest" "$work/reports"
~~~

Use matching DiscUtils binaries from revision 385c59c7 for this phase, or point probe directly at the DLL from the Windows handoff. The analysis verifies all seven lengths and SHA-256 values, source hashes and IDs, guest partition GUIDs, NTFS volume serials, geometry, initialized spans, dirty bits and journal status. It writes one .inspect.json per image, six parent-child comparisons and four direct workload/control comparisons, each as JSON and a readable table. Target summaries include the corresponding control delta. Use a fresh output directory for each analysis. For later repetitions, point the analyzer at one complete set of seven sealed pairs.

~~~bash
# Detailed single-pair output, including changes in FILE attributes and transitions
python3 -B "$tools/compare_snapshots.py" "$work"/reports/*-30-seed-*.inspect.json "$work"/reports/*-32-ordinary-*.inspect.json

# Independent ntfs-3g cross-check on one temporary partition at a time
python3 -B "$tools/analyze_run.py" "$probe" "$dest" "$work/independent" --ntfs-3g
~~~

If ntfs-3g rejects a divergent mirror, keep its error, the read-only inspector report and the sealed image. Record the rejection separately from the native observation. The scripts use unreplayed read-only volume streams. The optional verifier checks the first mapped run, raw hashes, ntfscat fixups and the primary MFT bitmap. Inspector coverage requires one recognized NTFS partition, an inactive VHDX log, standalone media, complete initialized FILE/zero slots and supported 512-byte fixup units. Incompatible, truncated or torn inputs require investigation.

## Reading the result

Compare all slots, particularly 5, 9, 15, 16, 23, 24 and the selected ordinary file. Separate raw equality, restored sector tails, masked USA storage, and normalized bytes through the FILE used length. The attribute comparisons cover resident values and on-record nonresident descriptors. FILE allocation or release is visible through the in-use flag. A changed sequence on two live endpoints indicates reuse. Multiple intervening operations can leave the same endpoint.

A changed primary with an unchanged stale mirror argues against maintenance of that slot in this workload. A changed mirror that follows a changed primary supports synchronization by clean dismount on this build. A target that changes in both workload and control needs an additional distinguishing operation or repeat. Partial convergence, header-only changes and unmodified targets remain distinguishable in the reports. For root or ordinary, confirm the actual timestamp or three-byte payload. For security, look for changed descriptor-stream lengths or security index attributes. If only nonresident contents changed, increase the number of distinct DACLs on a new sibling. A control or workload with unchanged boundary records gives no upper bound on the maintained range.
