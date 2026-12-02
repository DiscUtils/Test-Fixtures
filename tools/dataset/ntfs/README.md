# NTFS tooling

## Read a mirror snapshot

[MirrorInspect](MirrorInspect/Program.cs) opens a standalone VHDX read-only, selects its single NTFS partition, analyzes the journal, and reads the unreplayed metadata streams. The output is JSON. It includes the container and volume geometry, volume flags, journal status, three mirror lengths and a comparison for every logical mirror slot. Both sides include raw and USA-normalized SHA-256 digests, names, flags, record sequence number, log file sequence number (LSN) and update sequence word (USA tag).

Run from the Test-Fixtures repository root. Supply the directory of already-built, matching .NET 10 DiscUtils binaries from the LTRData fork. The project lists the required DLLs. The example uses SDK 11.0.100 with the .NET 10 targeting pack and runtime. It places build products outside both repositories.

```sh
work=$(mktemp -d)
dotnet build tools/dataset/ntfs/MirrorInspect --artifacts-path "$work/build" \
  -p:DiscUtilsBin=/home/olof/src/DiscUtils/Library/Release/net10.0
probe="$work/build/bin/MirrorInspect/debug/MirrorInspect.dll"
dotnet "$probe" dataset/ntfs/w2025-kitchen-64k.vhdx > "$work/64k.json"
```

For independent tools, append `--export-partition "$work/partition.raw"` to the inspection command. This creates a sparse copy of the selected partition in a new file. The inspector uses `NtfsJournalMode.Ignore` when reading records. It compares all bytes of each slot, restores the protected 512-byte tails, compares again, then compares with the update sequence array (USA) storage masked. The final comparison trims trailing slack to the FILE header's used length. Restored payload, FILE flags, sequence number and LSN are preserved. An all-zero logical slot has no decoded FILE comparison.

The inspector is scoped to the measured layout. It requires a partitioned standalone VHDX with an inactive VHDX log, one recognized NTFS volume, a nonresident unnamed mirror data attribute and whole, initialized logical mirror slots. It rejects unexpected signatures, unsupported protection layouts and torn fixups. It reads through DiscUtils stream mappings. Its hashes describe FILE records, including resident attributes and nonresident stream descriptors. Changes inside a nonresident stream can leave its FILE record identical.

## Reproduce the imported fixture survey

The [independent verifier](MirrorInspect/verify_inventory.py) takes the built DLL and walks the provider manifest for imported fixtures. Native checkpoints under mft-mirror are verified by the paired-run analyzer below. It requires Git, Python 3.11+ and the ntfs-3g commands `ntfsinfo`, `ntfscluster` and `ntfscat` on PATH. The investigation used ntfs-3g 2022.10.3. Allow temporary space for one sparse partition copy at a time. Neither command needs a mount or root privileges.

```sh
python3 tools/dataset/ntfs/MirrorInspect/verify_inventory.py "$probe" > "$work/records.tsv"
diff -u dataset/ntfs/mft-mirror/inventory-2026-12-01-records.tsv "$work/records.tsv"
```

The verifier checks each VHDX length and SHA-256 against its committed LFS pointer and the contributor's matching manifest or conversion sidecar. On the temporary partition it checks the NTFS geometry, volume information and mirror sizes with `ntfsinfo`. It locates both data runs with `ntfscluster`, hashes the raw slots directly, and checks the normalized bytes against `ntfscat`'s independently fixup-restored streams. It also checks each primary FILE in-use flag against the corresponding bit in the primary MFT bitmap. The verifier checks that the mirrored range fits the first data run of each stream, as it does on all imported fixtures. The report and TSV give the expected results. [Investigation report](../../../dataset/ntfs/mft-mirror/inventory-2026-12-01.md)

The [bounded follow-up runbook](pressure.md) uses the reviewed Server 2025 format copy for one space-pressure attempt. It includes the conditional sibling checkpoints, Linux verification and retention criteria.

## Compare clean native Windows observations

The [Server 2025 experiment](../../../dataset/ntfs/mft-mirror/windows-server-2025/512e-64k/README.md) includes the Windows entry point, external-disk procedure and Linux analysis commands. Compare two current inspector JSON files with `python3 -B tools/dataset/ntfs/MirrorInspect/compare_snapshots.py BEFORE.json AFTER.json`. Add `--json` for header and attribute deltas on both sides of each slot. Old inventory TSVs remain usable as static observations. Paired comparisons require the additional fixed and used-byte digests from the current inspector. The analyzer verifies the real VHDX bytes, source lineage and clean state before interpreting the targeted workloads.
