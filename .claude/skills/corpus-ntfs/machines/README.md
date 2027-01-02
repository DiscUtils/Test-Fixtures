# The Windows machines of the NTFS corpus

NT 4.0 writes version 1.2, Windows 2000 writes 3.0 and the upgraded volume, Windows Server 2025 writes 3.1 and is the reference reader
(SI-140). The two old ones run in QEMU inside WSL, without a window and without a network. The server runs on Hyper-V.
The design with its sources is part D of `.corpus-work/ntfs/SCOPE-REPORT.md`.

## What you do

`<fixtures>` is the folder two above the repository checkout (`CORPUS_FIXTURES` names another).

1. **Discs and keys** go into `<fixtures>\media\windows`:
   - `nt4-sp1-en\winnt40wks_sp1_en.iso`, `Windows 2000 Professional.ISO`, `26100...SERVER_EVAL_x64FRE_en-us.iso`
   - `Keys.txt`: a line `NT 4.0 Workstation:` with its keys below, a line `Windows 2000 Professional:` with its keys below.
     The scripts read it when they need a key, never show one, and blank them in every text that leaves a machine.
2. **Read `hyperv\setup-hyperv.ps1`, then run it once** in a PowerShell window started as administrator, in the repository's folder:

       powershell -ExecutionPolicy RemoteSigned -File .claude\skills\corpus-ntfs\machines\hyperv\setup-hyperv.ps1

   It says what it will do and waits for `yes`. It asks for a password that you choose, waits about half an hour, and says "Done".
   Then sign out of Windows and in again. `remove-hyperv.ps1` in the same folder takes everything back.
3. **Say that the old machines may be installed.** Nothing else is needed from you for them.

Three things to know about the server:
- Its network is an *internal* switch: only this PC and the machine. A *private* switch would shut out this PC too, and with it SSH.
- The evaluation wants to be activated over the internet within 10 days. For that, once: in the administrator window
  `Connect-VMNetworkAdapter -VMName corpus-server2025 -SwitchName 'Default Switch'`; then open the machine's screen with `vmconnect localhost corpus-server2025`, sign in, and type

      Set-NetIPInterface -InterfaceAlias Ethernet -Dhcp Enabled
      cscript C:\Windows\System32\slmgr.vbs /ato
      Set-NetIPInterface -InterfaceAlias Ethernet -Dhcp Disabled
      New-NetIPAddress -InterfaceAlias Ethernet -IPAddress 192.168.213.2 -PrefixLength 24

  (`Get-NetAdapter` shows the adapter's name if it is not `Ethernet`). Then the first command again with `-SwitchName corpus-internal`. Updates are off, so the build stays the same.
- **The antivirus stays on inside it.** It may open files on the disks under test. `prepare-machine.ps1` does not change that; it is for you to decide.

## The old machines

In WSL as root (`wsl -d Ubuntu -u root`), from `host/`:

| Command | Does |
|---|---|
| `sh build-readers.sh` (as the WSL user, not root), `sh ../job/build.sh <lab>/build` | once: the readers for the checks, and `job.exe` |
| `python3 machine.py prepare nt4` | setup disk from the disc, with the answer file and the first key (`--key 2` for the next) |
| `python3 machine.py try-keys w2k` | prepares and installs with each key of `Keys.txt` in turn, once, until setup takes one; a refusal should cost about 7 minutes (no real one has met this code yet: the second key was taken). A refused key is kept as a hash in `w2k/tried` and not tried again; if a refusal is in doubt, take its line out. Needs `w2k/refused.png`, the picture of setup's refusal, which only the script looks at |
| `python3 machine.py install nt4` | installs; watched, 90 minutes at most; the result is `base.raw`, read-only from then on |
| `python3 machine.py run nt4-job0` | one job on a throwaway copy, then the outside checks. If no word comes from our service in 2 minutes, a picture and one more start |
| `python3 machine.py check RUN_FOLDER` | the outside checks again on a finished run |

The same with `w2k`. Order: `nt4-job0`, `nt4-4k`, `nt4-4k-idle`, `nt4-forms`, `nt4-unclean`, `nt4-replayed` (NT 4.0 replays the newest checked `nt4-unclean`), `nt4-convert`; `w2k-job0`, `w2k-forms`, `w2k-upgraded` (takes the newest
checked `nt4-forms`), `w2k-unclean`, `w2k-replayed`. No real job before job 0 has passed.

`<lab>` is `ntfs-lab` in that user's home folder (`LAB` names another). Everything of a run is in `<lab>/runs/<job>-<time>/`: `host.log`, `serial.log` (live), `texts/` (job log, listing, setup logs), `check.txt`, `result.json`, a
screenshot if it did not end by itself, and the image `<job>.img`: one volume, cut out by the partition table. After a failure the system disk of that run stays.
**`<lab>/nt4` and `<lab>/w2k` hold Windows and a key:** they stay on this PC.

The checks want every stream right from two of three readers (The Sleuth Kit, ntfs-3g, libfsntfs). A reader may refuse one, which is noted; wrong bytes from any of them fail. The Sleuth Kit, libfsntfs and `ntfsls` also walk the folders: every name has to be the job's, by two of them or more.
`host/linux-readers.sh OUT IMAGE...` keeps what ntfs3, `ntfsinfo` and `ntfsrecover` say of a volume.
NT 4.0 needs `-cpu pentium` and the plain VGA card, as `machine.py` has it. Windows 2000 runs on pentium3 with the cirrus card. A `hole` right after `file` and `sparse` left clusters of zeros and no hole there: `flush` first (a wait, or `sparse` before the contents, worked too); right after an upgrade the first `close` can fail with 21, so close twice.
For the server a run's image, `result.json` and `texts/log.txt` are copied to `machines\nt4\runs\<run>\` or `machines\w2k\runs\<run>\` beside the repository; `server/jobs/s-old.ps1 -Runs FOLDER,...` has it list them, upgrade a copy and run `chkdsk`.

A failed installation: read `host.log`, the screenshot and `texts/`. `CMDLINES.TXT` there but no `HELLO` on the serial line: our program failed. Neither: setup did.
A text screen (720x400) is never the key page. A screenshot of setup's key page shows the key: such a picture is not opened in a chat or copied anywhere.
Second ways: another `CPU=`, then `ACCEL=tcg`, in front of the command; then those of part D1.

## The server

Everything is in `server/` and runs on this PC in PowerShell 7, without a window. A job is a script that loads `lab.ps1` and calls `Invoke-Job`: it starts from a checkpoint, talks to the machine over SSH, and ends at the clean

A volume above 2 TiB needs a GPT: `host/gptdisk.py SRC.vhdx DST.vhdx` makes the disk and its `.sha256`, and `jobs/p2.ps1 -Read` takes the `.vhdx`. Listings of such a volume and of very large sparse files skip the unwritten space.
checkpoint with the machine off, whatever happened. Runs are in `<fixtures>\machines\server2025\runs\<job>-<time>\`: `host.log`, every script with its output, the images, views and `result.json`.

| Command | Does |
|---|---|
| `tool/build.ps1 -Out <fixtures>\machines\server2025\tool` | builds the lister `ntfsref.exe`; `job.exe` lies beside it |
| `jobs/prepare.ps1` | makes the checkpoint `jobs-ready` from the clean one. **Again after every change of `guest.ps1`, `ntfsref.exe` or `job.exe`** |
| `jobs/job0.ps1` | the way there and back; first after any change |
| `jobs/proof.ps1 [-Only p-links,...]` | the proof of the reference: volumes of the main forms (`jobs/proof/*.job`), written, listed read-only and compared |
| `jobs/s-*.ps1` | the tests S1 to S15 of the scope report; `s-old.ps1` and `s-old-log.ps1` take volumes of the old machines |
| `test-compare.py RUN...` in WSL as root | plants faults into the listings and images of finished proof runs; every one has to be found |

- **The machine is only ever `corpus-server2025`, by name. No image is ever attached to this PC.** The checkpoint `clean-activated-2026-12-29` is never changed.
- `Read-Image IMAGE NAME ro|child` has the server list an image; `ro` only for a volume with a clean log. `child` also brings back the volume as the mount left it (`Receive-Volume NAME-after`).
- On some volumes with broken runs or sizes the driver never returns when `ntfsref list` is the first to open the broken file. Give the volume a drive letter and the list `first=PATH` of that file; turn self-healing of the child off before, or the driver cuts the file after the first error and the listing shows the repair.
- `Compare-View` holds a listing against the job, `rawntfs.py` (ours), The Sleuth Kit, libfsntfs and Linux ntfs3 (`outside.sh`, kernel from `host/build-ntfs3-kernel.sh`). Exit code 0 only if every reader read the volume and every difference is in
  `known-differences.tsv`; a rule there holds only under its condition.
- To leave a volume unclean: work ending with `flush`, then `Stop-Hard`. A volume that has never been closed since `format` is still version 1.2; close and open it first.
- A guest without automount leaves a volume offline: `ntfsref online`. Mounting a volume writably changes its log, so copies are taken from the disk while it is offline.

## The job language

One step per line, read by `job.exe` (`job/job.c`) and by `host/jobmodel.py`, which works out from it what must be on the volume. `#` starts a comment. `#:` belongs to the
next step: the form it makes in words, which nothing checks, then the checks that prove it, each after a `|` (words: `form()` in `host/check-image.py`). Words with spaces in quotes; `\u65e5` is a UTF-16 unit;
sizes take `K`, `M` or `0x`. In front of a step: `may` (the job goes on if it fails, and the checks leave it out), `limit=SECONDS` (default 60).

| Step | |
|---|---|
| `signature HEX` | the target's disk signature: the only disk the job touches |
| `base JOB` | the target is a copy of that job's image |
| `tool "ANSWERS" COMMAND ...` | runs a program of Windows; `{T}` is the target's letter; a comma in the answers is Enter; `-` for none |
| `tool "script" catalog/ntfs/jobs/NAME.ps1` | server only: runs that file as LocalSystem after `server/forms.ps1`, which holds what no command line of Windows offers (positions, streams, control codes, raw sectors); the log gets the SHA-256 of both |
| `mkdir P`, `delete P`, `rename P Q`, `size P N`, `flush P`, `attr P BITS` | |
| `file P CONTENT`, `append P CONTENT`, `posix P CONTENT` | new file or stream (`P:name`); at its end; new, with the case of the name told apart |
| `many DIR N PREFIX SUFFIX`, `streams P N PREFIX SIZE`, `weave P Q ROUNDS CHUNK` | many files; many streams; two files that grow in turn |
| `link NEW OLD`, `ea P NAME HEX`, `times P CREATED ACCESSED WRITTEN` | through the backup calls; FILETIME values |
| `owner P SID SID`, `acl P empty\|null\|many N\|+SID:MASK:FLAGS...` | |
| `compress P`, `sparse P`, `hole P START LENGTH`, `junction P TARGET`, `objid P HEX` | the last four from Windows 2000 on |
| `settings`, `query`, `list FILE`, `idle SECONDS`, `close`, `cut` | `list` writes the writer's own listing to the log disk |

Content: `str "text"`, `rand SEED SIZE`, `text SIZE`, `fill HH SIZE`, `mix SEED SIZE UNIT` (text, random, zeros, half and half, in turn).

## Tests that need no Windows machine

| Test | Shows |
|---|---|
| `job/build.sh OUT`, then `job/imports.py job.exe KERNEL32.DLL ADVAPI32.DLL` with the disc's own files | `job.exe` can load on that release |
| `python job/test-folder.py job.exe NEW_FOLDER` on Windows | its steps make what the model says; its listing is right |
| `python3 host/test-checks.py KITCHEN_VOLUME SCRATCH` | the checks accept what is right and find planted faults |
| `python3 host/test-chain.py NEW_FOLDER` as root | the way from the setup disk to the image, with FreeDOS in place of Windows, and every bad ending |

`host/build-readers.sh` builds Sleuth Kit, libfsntfs and the ntfs-3g tools into `~/ntfs-lab/readers`.
