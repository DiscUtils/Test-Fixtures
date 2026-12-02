# F19 pressure experiment on Server 2025

The single question is whether ordinary native allocation can produce a changed FILE at 16–23 on the reviewed volume. A new overflow segment of the MFT at 12–15 is also informative. The first run already established that root 5 and security base 9 followed, while changes to 30, 32–34, 38 and the security extension 39 had stale mirrors. [Reviewed experiment](../../../dataset/ntfs/mft-mirror/windows-server-2025/512e-64k/results-26100.33822.md)

## Run once on the VM

Use a fresh elevated **64-bit Windows PowerShell** session on Server 2025 build 26100.33822, with the Hyper-V VHD and Storage cmdlets and the .NET 10 runtime used for the first run. Place the new execution archive at C:\Temp\F19-pressure-server2025.zip. The existing C:\F19-output can supply the original format image and its matching receipt. If those are elsewhere, copy just the archived 00-format VHDX and .mirror.json into C:\F19-baseline and use that directory in the command. Keep the source and all siblings detached. Use a new local output directory on a drive separate from the test disk.

~~~powershell
$ErrorActionPreference = 'Stop'
Expand-Archive -LiteralPath C:\Temp\F19-pressure-server2025.zip -DestinationPath C:\F19-pressure-tools
Set-Location C:\F19-pressure-tools
$stem = 'win-build26100-512e-64k-00-format-0f436ffd81ae4c21865e876b83904069'
$baseline = Join-Path 'C:\F19-output' ($stem + '.mirror.json')
.\Start-F19Pressure.ps1 -SourceObservation $baseline -OutputDirectory C:\F19-pressure
~~~

The launcher pins the 104,857,600-byte baseline, SHA-256, native build, volume serial, GPT partition identity and 512e/64 KiB geometry. It hashes and inspects the detached source, verifies the full copy before each mount and uses the existing disk identity checks and clean sealing path. Leave the output directory and its original contents in place after the run. Capture any console error if the process stops before it can create a summary.

## Allocation sequence and limits

Sixteen three-byte creates consume some of the original 26 free ordinary FILEs at 38–63. The first file doubles as the filler. Each subsequent increment sets a bounded length, writes reproducible nonzero-pattern data and flushes/closes the file. The run samples actual allocation, MFT valid length and available space. It aims to leave one 64 KiB cluster available to the caller, then tries more three-byte creates. Space accounting and NTFS allocation are dynamic. An earlier refusal is a result worth recording.

| Parameter | Default | Reason |
|---|---:|---|
| -MaxFillerMiB | 1,000 | The fresh baseline reported 994.7 MiB free. A single nonsparse, uncompressed stream can approach pressure within this ceiling. Writes are at most 4 MiB and cluster-aligned at the end. |
| -MaxFiles | 512 | Includes the filler and all small files. Enough to cross the initial 64-FILE MFT several times if it grows. |
| -MaxSeconds | 300 | One wall-clock deadline from baseline inspection through both optional children. Check before each workload iteration and new checkpoint. An in-flight OS call, final queries, preparation, flush, detach, hashing and offline inspection can finish afterward. |
| -MaxCheckpoints | 3 | One private pressure image, plus one sibling pair only if the seal contains a verified ordinary target and budget permits both. The existing format is the common ancestor. |
| -MaxTempMiB | 3,584 | Budget for the entire new capture directory. Before starting a checkpoint reserve 1,168 MiB of headroom (1,024 MiB virtual disk, 128 MiB dynamic-container margin, 16 MiB reports). Check actual bytes and available local host space. A failed stage may leave its one working copy. |

After each file creation or filler increment, the guest records the file ID for a new file and queries in-use records descending from 23. NTFS can return a lower ordinal. The probe checks the returned ordinal against the embedded FILE number and inspects the in-use flag, sequence and full base reference. It checks for a live 16–23 or a reference to MFT base 0 from 12–15, including at the first mount sample. Live checks observe operation endpoints. Transient allocations released between observations and changes to unused templates can be assessed only where captured. [Microsoft FILE-record query](https://learn.microsoft.com/en-us/windows/win32/api/winioctl/ni-winioctl-fsctl_get_ntfs_file_record)

Stop on the first candidate, capacity refusal, exhausted budget or unexpected failure. The write exception and attempted operation identify disk-full errors 39/112, exhausted disk resources 314 and filesystem limitation 665 separately. Only the first two disk-full codes establish that Windows reported disk full. A checksum, identity, live-query, geometry, access or other unexpected error fails the job. A failure during flush, dismount or inspection also prevents further stages. Keep partial evidence and end the run there. [Windows errors 0–499](https://learn.microsoft.com/en-us/windows/win32/debug/system-error-codes--0-499-) · [Windows errors 500–999](https://learn.microsoft.com/en-us/windows/win32/debug/system-error-codes--500-999-)

A low file created by this workload must have its live full ID, sequence, name and three seed bytes confirmed. If less than 4 MiB remains and a separate high-slot filler was grown, the workload checks its original ID, logs its size, truncates that filler and verifies the target again. This preparation precedes the common seal. At exhaustion without a candidate, the filler stays in place. The seal contains the target only if it survives dismount. MirrorInspect must confirm the primary bitmap, FILE flag, sequence-derived full ID, base reference, name and resident unnamed data hash before either child can start. The control mounts a copy of the seal without an intentional target operation. Its sibling verifies identity, writes AA BB CC over 11 22 33 in place, flushes, then checks the identity and bytes again. Both inspections independently check the on-disk resident value.

## Output and transfer

- **pressure-run.json** contains the baseline ID/hash, actual limits and deadline, ordered checkpoint IDs, pressure stop, child disposition and any captured error. **baseline.inspect.json** adds the bitmap and any record-0 attribute-list entries to the existing per-slot measurements.
- **40-pressure**, optionally **41-pressure-control** and **42-pressure-overwrite**, each yield a sealed read-only .vhdx, a .mirror.json receipt with actual length, SHA-256 and source, and an .inspect.json. The two children have the same source hash. Each GUID.job.json and GUID.result.json records the request and actual guest outcome. The pressure result includes file IDs, samples, last operation, capacity refusal where applicable, filler sizes and any truncation. A *.work.vhdx or failed .result.json is diagnostic evidence.
- First transfer **all JSON files** to a new Linux directory, for example /tmp/F19-pressure-return, and include console errors if any. Retain the original Windows output unchanged. If a target, a reserved extension, an unexpected low-slot delta or conflicting evidence appears, transfer the corresponding sealed images for byte verification. The format image and its original mount control already exist in Test-Fixtures.
- Retain small logs, measurements and comparisons on an inconclusive run. Consider a single pressure after-image for a confirmed MFT extension, or the common pressure seal and matched children for a discriminatory overwrite. Admit binaries only after verifying them and identifying the question each retained image answers. At that time add actual lengths to the existing provider inventory and verify the LFS pointers. This preparation adds no fixture entries.

## Analyze on Linux

Run from the existing Test-Fixtures checkout. Use the same portable probe from the extracted archive. Here the bundle is in /tmp and the transferred output is /tmp/F19-pressure-return. Each report directory must be new.

~~~bash
cd /home/olof/src/Test-Fixtures
tools=tools/dataset/ntfs
probe_dir=$(mktemp -d)
unzip -q /tmp/F19-pressure-server2025.zip -d "$probe_dir"
probe="$probe_dir/probe/MirrorInspect.dll"
fixtures=dataset/ntfs/mft-mirror/windows-server-2025/512e-64k
base="$fixtures/win-build26100-512e-64k-00-format-0f436ffd81ae4c21865e876b83904069.mirror.json"
python3 -B "$tools/MirrorInspect/analyze_pressure.py" "$probe" "$base" /tmp/F19-pressure-return /tmp/F19-pressure-measurements --measurements-only
~~~

After transferring all sealed children, run the command below. It checks image lengths and hashes, reproduces the Windows inspection JSON, verifies the actual parent edges and compares both siblings directly. The optional independent check needs ntfs-3g tools and temporary space for one exported partition (allow 1 GiB). It uses the established verifier for the mirrored prefix within each stream's first data run. A changed layout that this verifier rejects needs separate read-only examination.

~~~bash
python3 -B "$tools/MirrorInspect/analyze_pressure.py" "$probe" "$base" /tmp/F19-pressure-return /tmp/F19-pressure-verified --ntfs-3g
~~~

The measurement-only path still hashes and inspects the local format image and uses its archived mount-control measurements. Only the full verification establishes that the transferred child bytes reproduce the observations. Read each per-record JSON/text comparison. Inspect prior mirror state, bitmap transitions, primary and mirror used-byte deltas, header/attribute changes and final equality separately. MFT extension claims require both the nonzero base-0 reference with its sequence and matching record/sequence/attribute entries in the MFT attribute list. A live query hit without a reciprocal link is a candidate. A release or divergent write during dismount can also leave an inconclusive observation.

| Meaningful pressure observation | F19 consequence |
|---|---|
| Changed primary at 16–23 and a corresponding mirror change | Contradicts a strict ceiling of 16 for this inclusion. Compare the allocation and overwrite separately. |
| Changed primary at 16–23 and stale mirror contents | Contradicts unconditional maintenance through 23 for this exclusion. |
| Changed MFT segment at 12–15 with a matching mirror change | Additional evidence for maintaining higher reserved FILEs. |
| Changed reserved segment with stale mirror contents | Revisit the rationale for covering every eligible reserved FILE. |
| Unchanged meaningful fields, missing reciprocal proof, a refusal or resource stop without a suitable change | Inconclusive. End this bounded investigation and take the documented conservative policy to review. |

## Linux validation before handoff

The Release probe built against the same DiscUtils dependency binaries as the first handoff. Its pressure view reproduced the archived format fields and added an eight-byte bitmap, 64 primary allocation flags, a 65,536-byte MFT and an empty MFT attribute list. Independent ntfs-3g reads verified all 64 pairs, including FILE numbers 12–23, flags and zero base references. PowerShell syntax checks and compilation of the native helper ran on Linux. Mocked file IDs, live samples and space accounting exercised bounded creates, filler growth, candidate detection, pre-seal truncation, control and same-file overwrite. Synthetic low-slot measurements exercised the stale/followed comparisons and the reciprocal extension checks. The Windows FSCTL calls, allocator choice, actual capacity refusal and clean dismount at pressure await the VM run.

## Rebuild the portable archive

Build MirrorInspect in Release with the .NET 10 DiscUtils binaries as described in the NTFS tooling README. Use the resulting release directory as PROBE_BUILD and run from the Test-Fixtures root. The archive is a portable execution artifact containing scripts, documentation and runtime files.

~~~bash
bundle=$(mktemp -d)
mkdir "$bundle/probe"
cp tools/dataset/ntfs/{F19Volume.cs,Invoke-NtfsDiskStage.ps1,Invoke-NtfsTestWorkload.ps1,New-NtfsTestDisks.ps1,Invoke-F19PressureWorkload.ps1,Start-F19Pressure.ps1,pressure.md} "$bundle/"
cp "$PROBE_BUILD"/*.dll "$PROBE_BUILD"/MirrorInspect.{deps,runtimeconfig}.json "$bundle/probe/"
(cd "$bundle" && zip -q -r /tmp/F19-pressure-server2025.zip .)
~~~
