# Lab dataset tools (C#, .NET 11)

The tools that build the NTFS and ReFS lab datasets under `dataset/` on Windows lab VMs and handle them afterwards. They are a C# port of
the PowerShell scripts of DiscUtils' `tools/lab` and `tools/dataset` (New-NtfsLabFixture.ps1, New-ReFsLabFixture.ps1,
LabBuilderCommon.ps1, LabTransport.psm1, Invoke-LabFixture.ps1, Invoke-LabRemote.ps1, Build-Dataset.ps1, Build-DatasetEntry.ps1,
ConvertTo-SparseVhdx.ps1, Export-DatasetManifest.ps1, Export-/Expand-DatasetArchive.ps1, Measure-ImageCoverage.ps1). They write the same
content (from the same seeds) and the same manifest format, so the DiscUtils tests read their output as they read the PowerShell-built
datasets.

| Project | Output | What |
|---|---|---|
| `src/LabFixtures.Common` | library | What every generator and the orchestrator share, on any OS: argument reader, generator host (`build`, `help`, `cleanup` helper), builder base (steps log, notes, optional steps, tools, JSON and side files), seeded content and file writes, the manifest walk, the VHD footer and the sparse VHDX writer, the dedup content. |
| `src/LabFixtures.Common.Windows` | library | What the Windows generators share: Win32/NT interop (EAs, reparse points, streams, integrity, privileges), virtual disks (virtdisk.dll), the Storage CIM classes (initialize, partition, format, flush), the image builder (`LabBuilder`: letter, image, cut-off copy), the `as-system` and `cleanup` commands, the role cmdlets. |
| `src/LabFixtures.Ntfs` | `ntfs-fixture.exe` | The NTFS generator. Runs on a VM, elevated: makes the image, writes a scenario, reads the manifest back. |
| `src/LabFixtures.ReFs` | `refs-fixture.exe` | The ReFS generator, the same way. |
| `src/LabFixtures.Orchestrator` | `lab-orchestrator.exe` | Runs on the machine that drives the builds: copies a generator to a VM, runs it, pulls the image, manifest and side files (hash checked, nothing left on the VM), builds whole recipes with the VMs in parallel, and holds the dataset tools. |
| `recipes/ntfs.json`, `recipes/refs.json` | | The recipes: the generator (`builder`), the VMs and one entry per image (unchanged from the PowerShell era apart from `builder`). |

## What you need

- The VMs of the recipe, with the same Windows builds (`vms` in `recipes/*.json`):

  | VM | Windows | Build | ReFS | NTFS images |
  |---|---|---|---|---|
  | WIN2016 | Server 2016 | 14393 | 3.1 | `w2016-kitchen`, `w2016-dirtydata` |
  | WIN2019 | Server 2019 | 17763 | 3.4 | `w2019-kitchen` |
  | WIN2019PRE | Server 2019 Insider preview | 20236 | 3.5 | |
  | WIN2022PRE | Server 2022 Insider preview | 25941 | 3.10 | |
  | WIN2025 | Server 2025 | 26100 | 3.14 | `w2025-kitchen`, `-kitchen-64k`, `-kitchen-512`, `-kitchen-largefrs`, `-dedup`, `-dirtydata`, `-dirtynames`, `-dirtymeta` |
  | WIN2028PRE | Server vNext Insider preview | 29706 | 3.14 | `w2028pre-kitchen` |
  | WIN11 | Windows 11 24H2 or later (Dev Drive) | 26100 | 3.14 | |

  - NTFS is 3.1 everywhere; what differs is the features each Windows has (case-sensitive directories from 1803, WOF, deduplication)
    and the driver's on-disk choices. The ReFS version, layout and some counts come from the driver, so another build gives another dataset.
  - Each VM needs OpenSSH Server and an administrator account (default `lasse`). The generators need no .NET on the VM.
  - WIN2025 needs the Data Deduplication role (`FS-Data-Deduplication`) for the dedup images of both datasets.
- On the machine that drives the build: the .NET 11 SDK (to build) or the built orchestrator; OpenSSH's `ssh`, `scp`, `ssh-keyscan` and
  `ssh-keygen`; for password logins PuTTY's `plink` and `pscp` on PATH; and a login (an SSH key or a password file).
- Free space in the destination: about 15 GB for NTFS, 30 GB for ReFS while it runs (cut-off copies are raw 512 MB disks until they are
  made sparse).

## Building

```powershell
dotnet build tools\lab\LabFixtures.slnx
```

The orchestrator's build publishes both generators as self-contained single files (win-x64, about 40 MB each: the VMs need no .NET)
into `generators\win-x64\` next to `lab-orchestrator.exe` (`tools\lab\artifacts\bin\LabFixtures.Orchestrator\debug\`).
`-p:PublishGenerators=false` skips that. The two generators target Windows (Server 2016 and later); the orchestrator itself is plain
.NET 11. A generator for another OS (an ext3 one for Linux) builds on `LabFixtures.Common` only, is published for its runtime into
`generators\<runtime>\` (one more MSBuild call in the orchestrator's `PublishGenerators` target), and must have `build` and `cleanup`.

## The generators

```text
ntfs-fixture [build] --scenario <s> --name <n> [--work-dir C:\ntfs-lab] [--size-mb 1024] [--cluster-size 4096] [--large-frs]
                     [--source <gz>] [--folder <dir>] [--parts plain,largedir,...]
refs-fixture [build] --scenario <s> --name <n> [--work-dir C:\refs-lab] [--size-mb ...] [--cluster-size 4096|65536] [--sha256]
                     [--kernel-format CRC64|SHA256|XXH64] [--compression None|LZ4|ZSTD] ...   (refs-fixture help lists everything)
<generator> as-system --work-dir <d> --name <n> -- <build options>    the build as LocalSystem through a one-off scheduled task (EFS)
<generator> cleanup --work-dir <d> --name <n>                          detach and delete <n>.* in <d>
```

- Options are read with or without dashes and case, so `-ClusterSize 65536` (the recipes' PowerShell spelling) and `--cluster-size 65536`
  are the same. An unknown option is an error.
- The scenarios and their content are those of the PowerShell builders; `ntfs-fixture help` and `refs-fixture help` list them. The last
  output line is `DONE <image> <manifest>`; a failure prints `ERROR: ...`, also into `<name>.steps.log`, and exits with 1.
- The NTFS generator can be tried without a VM or an image: `--folder` writes a clean scenario into an empty folder and reads its
  manifest back (steps that need elevation go to the notes).

## The orchestrator

```powershell
$o = 'tools\lab\artifacts\bin\LabFixtures.Orchestrator\debug\lab-orchestrator.exe'
& $o build --recipe ntfs --dest D:\datasets\ntfs --list                # the queues
& $o build --recipe ntfs --dest D:\datasets\ntfs --only w2025-kitchen  # one image first; read its manifest's notes
& $o build --recipe ntfs --dest D:\datasets\ntfs                       # everything; built images are skipped
& $o fixture --generator refs --target WIN2025 --expect-name WIN2025 --dest D:\refs-lab --name w2025-sha256-4k --scenario checksum -- --sha256
& $o exec --target WIN2019 --command "fsutil fsinfo ntfsinfo C:"
& $o manifest --path D:\datasets\ntfs
& $o sparse --image D:\datasets\ntfs\w2025-dirtydata.raw --out D:\datasets\ntfs\w2025-dirtydata.vhdx
& $o archive-export --path D:\datasets\ntfs --out \\10.10.10.3\Temp\ntfs-lab.zip
& $o archive-expand --archive \\10.10.10.3\Temp\refs-lab.zip           # into dataset\refs of this repository
& $o coverage --file-system ntfs --repo C:\src\DiscUtils --root C:\src\Test-Fixtures --out ntfs-image-coverage.csv
```

`build` keeps the PowerShell behaviour: one queue per VM and one per `slow` entry, all in parallel, upgrades (`source`) last; the VM must
report the recipe's computer name; the manifest must record the recipe's Windows build (the driver only warns); cut-off images get a
fixed disk of `cutOffSizeMB`, an optional read-back on the same VM, a sparse `<name>.vhdx`, and their `.raw` goes to `unused\`; each
entry's log is `logs\<name>.log`; `manifest.json` is written at the end unless an entry failed.

On a VM the orchestrator runs only shell commands and the generator. A generator is copied once per version into the shell's tools
folder as `<generator>-fixture-<hash>[.exe]`, so several builds can share a VM.

### Shells

The orchestrator writes no command line itself: each VM has a shell (`IRemoteShell`) that knows its OS's conventions: the generators'
runtime and file name, the tools and work folders, path joining, quoting, and the few commands needed (exists, mkdir, install an
uploaded generator once, list side files, print the steps log). A recipe VM names it with `"shell"` (default `cmd`); `fixture` and
`exec` take `--shell`. A new shell is an implementation plus one entry in `RemoteShells`.

| Shell | OS | Generators | Tools folder | Default work folder |
|---|---|---|---|---|
| `cmd` | Windows (OpenSSH Server's default shell) | `win-x64`, `<generator>-fixture.exe` | `C:\lab-tools` | `C:\<generator>-lab` |
| `sh` | Linux and other POSIX systems | `linux-x64`, `<generator>-fixture` (made executable) | `/var/tmp/lab-tools` | `/var/tmp/<generator>-lab` |

`exec --script` sends a local PowerShell script to Windows PowerShell on a `cmd` VM, and a local sh script to `sh -c` on an `sh` VM.
`--as-system` exists only in the Windows generators.

### Transports

`--transport ssh` (the default and, so far, the only one). A transport implements `ILabTransport` (three calls: run a command in the
VM's shell, upload a file, download a file) and is added with one entry in `TransportFactory`'s registry: its name and how it is made
from the command line and a target. Nothing else in the orchestrator knows which transport it uses. Remote paths are the shell's
(Windows paths become `C:/x` for scp and `/C:/x` for pscp; Unix paths are passed as they are).

- **SSH.** Set only by options (no environment variables): a VM in `--key-hosts` (default `WIN2025`) logs in with the key `--key`
  (default `~\.ssh\refs_lab_ed25519`) through OpenSSH's `ssh`/`scp`; any other VM with PuTTY's `plink`/`pscp` and the password file
  `--password-file` (default `tools\lab\lab-password.txt`, git-ignored; only its path is handed to plink), with the host keys the server
  offers (`ssh-keyscan`, trust on first use). A VM name gets `--domain` appended (default `.localdomain`, `none` for bare names).
  `--user` (default `lasse`), `--ssh-options` (extra ssh/scp options for the key VMs).

## The manifest

`<name>.manifest.json`: `name`, `scenario`, `image`, `imageSha256`, `imageLength`, `builtOn`, `os`, the driver (`refsDriver` /
`ntfsDriver`), `clusterSize`, `notes` (steps Windows refused), `entries`, and for cut-off copies `before` (the state after the last
flush). Per entry: `path`, `directory`, `attributes`, `created`/`modified`/`changed` (FILETIME), `fileId`, `hardLinks`, `ea`, `reparse`,
`streams`, `caseSensitive`, `length`, `sha256`, `listedLength`. ReFS adds `sha256`, `kernelFormat`, `refsInfo` (and `refsInfoAtMount`
for read-backs and upgrades) and per entry `integrity` and per stream `snapshot`; the ReFS fixture scenarios write side files
(`<name>.ea.json`, `<name>.dirty*.json`). NTFS adds `bytesPerFileRecord`, `volumeSerial`, `ntfsInfo`, and per entry `basicAttributes`
($STANDARD_INFORMATION; `attributes` is the listing's copy), `linkCount`, `shortName`, `objectId` (null when there is none), `security`
(`sddl` of owner, group and DACL), `compressedSize`, `allocatedRanges` (sparse files), and streams on directories. In folder mode the
image fields are null.