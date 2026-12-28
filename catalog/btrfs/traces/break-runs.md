# Trace: the breaks of the rules applied and read on v7.3

Seen on 2026-12-28: linux v7.3 (`vm-run.sh --kernel 7.3-btrfs`, 4 KiB pages), btrfs-progs v7.3. Each break of each live rule was applied once to its base and read (`mount -o ro,subvolid=5`, list, stat, read every file), then `btrfs check --readonly`. Repairs were not run. The corrections are in the records.

## run/breaks-a: break elements of volume, tree, chunk, csum, log, space
- 64 live records, 83 elements, all applied (edit ok, none same-value or missing key), read with Linux v7.3 and btrfs check v7.3 --readonly (+ --check-data-csum).
- Reader path/action: no expectation contradicted. BTRFS-INV-LOG-002 hangs the mount (nologreplay mounts a, b, c). 12 records need a change (wrong.tsv): checker words or notes.
- Checker contradicted: BTRFS-INV-TREE-010 (run 1 exits 0, so no repair runs), BTRFS-INV-DEV-001 (exit 1, not 0). Settled from "unobserved" by run 1: BTRFS-INV-CHUNK-008, BTRFS-INV-DEV-006, BTRFS-INV-RAID-001, BTRFS-INV-SPACE-004 (exit 0), BTRFS-INV-DEV-008 (element 1), BTRFS-INV-TREE-001 (element 0) (cannot open).
- --repair not run (brief: readonly): fix-no-loss, fix-discards-data, report-only are only seen as "run 1 not 0"; BTRFS-INV-TREE-008 abort (rests on --repair looping) is unverified.
- agrees=no marks only the records whose checker word changes; notes-only corrections are agrees=yes.
- On the unbroken BTRFS-DEV-016 base btrfs check already exits 1 ("super total bytes ... smaller than real device(s) size"), so it cannot tell BTRFS-INV-DEV-007's breaks apart.
- btrfs check scans every attached same-fsid image; check verdicts come from a second pass with one multi-device set per boot.
- A hung mount blocks sync: BTRFS-INV-LOG-002 needs --smp 4 and a watchdog without sync (tmp/boots.sh, breaks.py).
- The BTRFS-INV-SPACE-005 rule's base TREE_RELOC window is narrow (2 of 3 tries). The BTRFS-INV-SPACE-005 write stays unobserved: 4 MiB rw write gave no error, placement not checked.

## run/breaks-b: break elements of the dir, inode, file, subvol rules on linux v7.3 and btrfs check v7.3

Counts: 61 live rules, 88 elements; all applied (ok 88, no-edit 0, same-value 0), all mounted or refused within the time limit; agrees yes 83, no 5.
wrong.tsv (4 records): BTRFS-INV-COMP-005 (256 KiB zstd window is read), BTRFS-INV-SYMLINK-002 (check reports element 1), BTRFS-INV-FILE-003 (check does test item size), BTRFS-INV-XATTR-001 (element 2 also breaks the tags).
Not run: repair runs, lowmem mode, the non-owner open of BTRFS-INV-XATTR-001, the NUL-byte and ".." variants of BTRFS-INV-DIR-005. So "fix-*" and "unobserved" checker words are not confirmed (readonly only).

### Facts worth keeping
- BTRFS-INV-COMP-002: EIO comes from the csum hole (csum failed), before any zlib message. BTRFS-INV-COMP-006: the mount succeeds, EIO from csum holes; check reports size mismatch, backpointer mismatch, csum missing.
- BTRFS-INV-SUBVOL-002: check --readonly exits 1 with "root item for root -9 ... outdated root item". BTRFS-INV-SUBVOL-004: check reports both the extent-tree mismatches and "refs mismatch found 1 expect 0".
- BTRFS-INV-SUBVOL-006: subvolid=256 and 257 mounts give ENAMETOOLONG. BTRFS-INV-SUBVOL-005: subvolid=256 mount fails for both elements. BTRFS-INV-SYMLINK-002/1: link/x gives ENOENT.
- BTRFS-INV-DIR-005/1: ls -a shows "." twice. All other reader expectations and unobserved problem strings (name too long, no inode ref, dup dir index, ...) matched.

Bases: built in the VM as the case's writer route says; base file names are the record's (/f) also where the case uses another name.
