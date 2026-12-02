# F19 native Windows interoperability acceptance

The transfer specimen is a standalone dynamic VHDX derived from the native Server 2025 format checkpoint. The committed manifest contains its exact hash, source identity, DiscUtils revision, directory entries, payload hashes, security descriptor, root timestamp and Linux verification results. Native results come from running the script on the VM.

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
