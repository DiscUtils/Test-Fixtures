# F19 native Windows interoperability acceptance

The transfer specimen is a standalone dynamic VHDX derived from the native Server 2025 format checkpoint. The committed manifest contains its exact hash, source identity, DiscUtils revision, directory entries, payload hashes, security descriptor, root timestamp and Linux verification results. Native results come from running the script on the VM.

## Verified Server 2025 run

On 2 December 2026, VPCWINSRV2025 (OS 10.0.26100.0) accepted the specimen produced by DiscUtils `0e4a7a30181f4dd1906cf0c0b3253eddfa151a66`. Both mounts verified all 120 file hashes and reported the expected root last-write time and f140 security descriptor. Both reported zero dirty flags before the workload and before clean dismount. Windows completed the writable phase's write, read and delete. The reference SHA-256 matched the export after the run. [Windows result](../../../../dataset/ntfs/mft-mirror/windows-server-2025/512e-64k/acceptance-0e4a7a30/result.json) · [Windows summary](../../../../dataset/ntfs/mft-mirror/windows-server-2025/512e-64k/acceptance-0e4a7a30/summary.txt)

Linux inspection opened the returned working VHDX read-only and exported its NTFS partition. MirrorInspect found a clean journal with zero redo or undo records. The ntfs-3g read-write probe returned 0. Directory enumeration and payload hashing recovered exactly f140–f259 with their expected contents. The root FILE timestamp and the descriptor stored under f140's security ID 265 matched the manifest. The ntfs-3g inventory check verified all 64 slots on each side against the inspector and confirmed raw primary/mirror equality at FILEs 0, 5 and 9. The archive retains the two original Windows reports and verification measurements. The working VHDX remains disposable. [Expected manifest](expected-manifest.json) · [Verified hashes and offline measurements](../../../../dataset/ntfs/mft-mirror/windows-server-2025/512e-64k/acceptance-0e4a7a30/verification.json)

## Generate a new specimen on Linux

From the existing Test-Fixtures checkout, with the DiscUtils dependencies already restored, Python 3.11 or later, the .NET SDK and the ntfs-3g utilities installed, choose a new output directory.

~~~bash
python3 tools/dataset/ntfs/acceptance/generate.py /home/olof/src/DiscUtils /tmp/F19-native-acceptance
out=/tmp/F19-native-acceptance
cp tools/dataset/ntfs/F19Volume.cs tools/dataset/ntfs/acceptance/Invoke-F19Acceptance.ps1 "$out/"
(cd "$out" && zip -q F19-acceptance.zip F19-acceptance.vhdx manifest.json Invoke-F19Acceptance.ps1 F19Volume.cs)
~~~

The generator copies the hash-pinned format checkpoint. It grows the directory index with 180 files, deletes the first 140, creates 80 empty files, assigns a new protected DACL to f140 and sets the root last-write time. The additional DACL operation exercises the stored security descriptor. The generator closes all writable handles before inspecting the standalone image, reopens it read-only and independently checks the exported partition with ntfs-3g. Creation times and VHDX header generations can differ between runs. Keep each exported image together with its own manifest. The archived manifest describes the reviewed transfer specimen.

## Transfer and run

These commands use OpenSSH on the Linux host and Windows VM. Supply the actual Windows SSH user and host. Alternatively, copy the same ZIP and the two result files through the VM's existing transfer channel. Use the same Windows account for transfer and the elevated shell. Detach other copies of the source disk family.

~~~bash
read -r -p 'Windows SSH user@host: ' vm
scp /tmp/F19-native-acceptance/F19-acceptance.zip "${vm}:F19-acceptance.zip"
~~~

In an elevated Windows PowerShell window on Server 2025 with the Hyper-V and Storage PowerShell cmdlets available:

~~~powershell
$zip = Join-Path $env:USERPROFILE 'F19-acceptance.zip'
$kit = Join-Path $env:USERPROFILE 'F19-acceptance'
Unblock-File -LiteralPath $zip
Expand-Archive -LiteralPath $zip -DestinationPath $kit
powershell.exe -NoLogo -NoProfile -ExecutionPolicy RemoteSigned -File (Join-Path $kit 'Invoke-F19Acceptance.ps1')
~~~

Start a fresh Windows PowerShell process for each execution. The script checks the required helper methods before mounting. It creates a new results directory, verifies the reference and copies it to working.vhdx there. Both phases check the container, unique disk and partition identities, drive-letter mapping, NTFS serial, geometry, payloads, DACL and dirty flags. The first mount is read-only and verifies the root timestamp. The second mount records the timestamp, performs a flushed write, read and delete, flushes the volume and cleanly dismounts. The script uses ordinary Windows volume operations and runs no repair. Retain the working copy on the VM for inspection if a check fails. For a retry, pass a new path with the script's -ResultDirectory parameter.

From the Linux shell that holds the vm variable:

~~~bash
mkdir -p /tmp/F19-native-acceptance/returned
scp "${vm}:F19-acceptance-results/result.json" "${vm}:F19-acceptance-results/summary.txt" /tmp/F19-native-acceptance/returned/
~~~

The JSON records each completed observation, the failing check if any, the source commit and the reference digest. A successful Windows run requires both phases to report a verified NTFS mount and clean dismount, all 120 payload checks in each phase, a successful native write/read/delete and an unchanged reference digest.
