# btrfs coverage report

Forms contained in a fixture against forms listed (catalog/btrfs/checklist.tsv, made by tools/corpus/common/checklist.py). `tally`: a fixture's image satisfies the form's case rule (catalog/btrfs/case-rules.tsv); `proven`: a per-case trigger and proof proved it in a fixture; `claimed`: only a build log introduces it.

**Total: 330 of 330 forms contained (100%).**

## By kind

| | listed | contained | tally | proven | claimed | with a rule | not tallied (`-`) |
|---|---:|---:|---:|---:|---:|---:|---:|
| case | 209 | 209 (100%) | 209 | 0 | 0 | 209 | 0 |
| invariant | 121 | 121 (100%) | 121 | 0 | 0 | 121 | 0 |

## By origin

| | listed | contained | tally | proven | claimed | with a rule | not tallied (`-`) |
|---|---:|---:|---:|---:|---:|---:|---:|
| broken | 121 | 121 (100%) | 121 | 0 | 0 | 121 | 0 |
| field-edit | 29 | 29 (100%) | 29 | 0 | 0 | 29 | 0 |
| old | 6 | 6 (100%) | 6 | 0 | 0 | 6 | 0 |
| writer | 174 | 174 (100%) | 174 | 0 | 0 | 174 | 0 |

## By scope

| | listed | contained | tally | proven | claimed | with a rule | not tallied (`-`) |
|---|---:|---:|---:|---:|---:|---:|---:|
| object | 128 | 128 (100%) | 128 | 0 | 0 | 128 | 0 |
| volume | 202 | 202 (100%) | 202 | 0 | 0 | 202 | 0 |

## By area

| | listed | contained | tally | proven | claimed | with a rule | not tallied (`-`) |
|---|---:|---:|---:|---:|---:|---:|---:|
| chunk | 78 | 78 (100%) | 78 | 0 | 0 | 78 | 0 |
| csum | 18 | 18 (100%) | 18 | 0 | 0 | 18 | 0 |
| dir | 42 | 42 (100%) | 42 | 0 | 0 | 42 | 0 |
| file | 47 | 47 (100%) | 47 | 0 | 0 | 47 | 0 |
| inode | 39 | 39 (100%) | 39 | 0 | 0 | 39 | 0 |
| log | 25 | 25 (100%) | 25 | 0 | 0 | 25 | 0 |
| space | 9 | 9 (100%) | 9 | 0 | 0 | 9 | 0 |
| subvol | 28 | 28 (100%) | 28 | 0 | 0 | 28 | 0 |
| tree | 22 | 22 (100%) | 22 | 0 | 0 | 22 | 0 |
| volume | 22 | 22 (100%) | 22 | 0 | 0 | 22 | 0 |

## Forms per fixture

| fixture | forms |
|---|---:|
| btrfs-files-plain | 52 |
| btrfs-forms-edited | 27 |
| btrfs-subvolumes-nested | 27 |
| btrfs-log-names | 25 |
| btrfs-compressed-kinds | 21 |
| btrfs-log-edited | 21 |
| btrfs-convert-unaligned | 18 |
| btrfs-log-files | 18 |
| btrfs-subvolumes-edited | 17 |
| btrfs-converted-ext4 | 15 |
| btrfs-inv-comp-006-b0 | 14 |
| btrfs-shared-extents | 14 |
| btrfs-super-edited | 14 |
| btrfs-inv-csum-001-b1 | 13 |
| btrfs-nodes-4k | 13 |
| btrfs-inv-comp-001-b0 | 12 |
| btrfs-inv-comp-005-b0 | 12 |
| btrfs-inv-file-010-b1 | 12 |
| btrfs-large-items | 12 |
| btrfs-quota-groups | 12 |
| btrfs-balanced-high | 11 |
| btrfs-device-sizes | 11 |
| btrfs-inv-comp-004-b0 | 11 |
| btrfs-inv-comp-005-b1 | 11 |
| btrfs-inv-dev-002-b0 | 11 |
| btrfs-inv-dev-007-b0 | 11 |
| btrfs-inv-raid-002-b0 | 11 |
| btrfs-inv-tree-002-b0 | 11 |
| btrfs-inv-tree-004-b0 | 11 |
| btrfs-inv-tree-005-b0 | 11 |
| btrfs-inv-tree-006-b0 | 11 |
| btrfs-raid0-files | 11 |
| btrfs-raid1-damaged | 11 |
| btrfs-raid5-damaged | 11 |
| btrfs-raid6-damaged | 11 |
| btrfs-replacing-no-source | 11 |
| btrfs-sprout-chain | 11 |
| btrfs-two-arrays | 11 |
| btrfs-clone-two | 10 |
| btrfs-high-addresses | 10 |
| btrfs-holes-explicit | 10 |
| btrfs-inv-chunk-005-b0 | 10 |
| btrfs-inv-chunk-009-b0 | 10 |
| btrfs-inv-comp-003-b0 | 10 |
| btrfs-inv-comp-003-b1 | 10 |
| btrfs-inv-csum-006-b0 | 10 |
| btrfs-inv-dev-006-b0 | 10 |
| btrfs-inv-dir-002-b0 | 10 |
| btrfs-inv-dir-004-b0 | 10 |
| btrfs-inv-dir-009-b0 | 10 |
| btrfs-inv-dir-011-b0 | 10 |
| btrfs-inv-dir-012-b0 | 10 |
| btrfs-inv-raid-001-b0 | 10 |
| btrfs-inv-subvol-002-b0 | 10 |
| btrfs-inv-subvol-003-b0 | 10 |
| btrfs-inv-subvol-004-b0 | 10 |
| btrfs-inv-subvol-006-b0 | 10 |
| btrfs-lost-data | 10 |
| btrfs-raid1-missing | 10 |
| btrfs-raid10-missing | 10 |
| btrfs-raid1c3-damaged | 10 |
| btrfs-raid5-missing | 10 |
| btrfs-raid6-missing | 10 |
| btrfs-raid6-missing-one | 10 |
| btrfs-raid6-three-missing | 10 |
| btrfs-replacing-no-target | 10 |
| btrfs-replacing-stopped | 10 |
| btrfs-stale-member | 10 |
| btrfs-verity-files | 10 |
| btrfs-58-devices | 9 |
| btrfs-balance-stopped | 9 |
| btrfs-changed-fsid | 9 |
| btrfs-device-gap | 9 |
| btrfs-duplicate-member | 9 |
| btrfs-empty-device-missing | 9 |
| btrfs-fsid-change-stopped | 9 |
| btrfs-inv-chunk-006-b0 | 9 |
| btrfs-inv-chunk-007-b0 | 9 |
| btrfs-inv-chunk-010-b0 | 9 |
| btrfs-inv-chunk-012-b0 | 9 |
| btrfs-inv-chunk-015-b0 | 9 |
| btrfs-inv-csum-001-b2 | 9 |
| btrfs-inv-csum-004-b0 | 9 |
| btrfs-inv-dev-001-b0 | 9 |
| btrfs-inv-dev-003-b0 | 9 |
| btrfs-inv-dev-008-b0 | 9 |
| btrfs-inv-dir-003-b0 | 9 |
| btrfs-inv-dir-005-b1 | 9 |
| btrfs-inv-dir-008-b0 | 9 |
| btrfs-inv-dir-016-b0 | 9 |
| btrfs-inv-dir-018-b0 | 9 |
| btrfs-inv-file-007-b0 | 9 |
| btrfs-inv-file-011-b0 | 9 |
| btrfs-inv-link-005-b0 | 9 |
| btrfs-inv-sb-009-b0 | 9 |
| btrfs-inv-space-005-b0 | 9 |
| btrfs-inv-subvol-001-b0 | 9 |
| btrfs-inv-subvol-005-b0 | 9 |
| btrfs-inv-subvol-005-b1 | 9 |
| btrfs-inv-subvol-007-b0 | 9 |
| btrfs-inv-subvol-009-b0 | 9 |
| btrfs-inv-verity-001-b0 | 9 |
| btrfs-log-large | 9 |
| btrfs-raid1-three | 9 |
| btrfs-replaced-device | 9 |
| btrfs-sectors-64k | 9 |
| btrfs-seed-device | 9 |
| btrfs-single-two | 9 |
| btrfs-sprout-added | 9 |
| btrfs-stray-device | 9 |
| btrfs-uneven-sizes | 9 |
| btrfs-converting-raid0 | 8 |
| btrfs-inv-chunk-001-b0 | 8 |
| btrfs-inv-comp-002-b0 | 8 |
| btrfs-inv-csum-001-b0 | 8 |
| btrfs-inv-csum-002-b0 | 8 |
| btrfs-inv-csum-003-b0 | 8 |
| btrfs-inv-csum-005-b0 | 8 |
| btrfs-inv-csum-008-b0 | 8 |
| btrfs-inv-csum-009-b0 | 8 |
| btrfs-inv-dir-006-b0 | 8 |
| btrfs-inv-dir-010-b0 | 8 |
| btrfs-inv-dir-014-b0 | 8 |
| btrfs-inv-file-006-b0 | 8 |
| btrfs-inv-file-008-b0 | 8 |
| btrfs-inv-file-008-b1 | 8 |
| btrfs-inv-link-006-b0 | 8 |
| btrfs-inv-log-001-b0 | 8 |
| btrfs-inv-sb-002-b0 | 8 |
| btrfs-inv-sb-003-b0 | 8 |
| btrfs-inv-sb-004-b0 | 8 |
| btrfs-inv-sb-011-b0 | 8 |
| btrfs-inv-space-002-b0 | 8 |
| btrfs-inv-space-003-b0 | 8 |
| btrfs-inv-subvol-008-b0 | 8 |
| btrfs-mixed-small | 8 |
| btrfs-old-addresses | 8 |
| btrfs-raid0-one | 8 |
| btrfs-raid1-files | 8 |
| btrfs-reused-devid | 8 |
| btrfs-sprout-alone | 8 |
| btrfs-thirty-devices | 8 |
| btrfs-v1-cache | 8 |
| btrfs-copies-newer | 7 |
| btrfs-csum-blake2 | 7 |
| btrfs-csum-sha256 | 7 |
| btrfs-csum-xxhash | 7 |
| btrfs-inv-chunk-002-b0 | 7 |
| btrfs-inv-chunk-003-b0 | 7 |
| btrfs-inv-chunk-004-b0 | 7 |
| btrfs-inv-chunk-008-b0 | 7 |
| btrfs-inv-chunk-013-b0 | 7 |
| btrfs-inv-dir-001-b0 | 7 |
| btrfs-inv-dir-005-b0 | 7 |
| btrfs-inv-dir-007-b0 | 7 |
| btrfs-inv-dir-013-b0 | 7 |
| btrfs-inv-dir-017-b0 | 7 |
| btrfs-inv-file-002-b0 | 7 |
| btrfs-inv-file-005-b0 | 7 |
| btrfs-inv-inode-001-b0 | 7 |
| btrfs-inv-inode-003-b0 | 7 |
| btrfs-inv-inode-004-b0 | 7 |
| btrfs-inv-link-002-b0 | 7 |
| btrfs-inv-subvol-006-b1 | 7 |
| btrfs-inv-symlink-002-b0 | 7 |
| btrfs-inv-tree-012-b0 | 7 |
| btrfs-log-hashed | 7 |
| btrfs-raid10-files | 7 |
| btrfs-raid10-two | 7 |
| btrfs-raid1c3-files | 7 |
| btrfs-raid5-files | 7 |
| btrfs-raid5-two | 7 |
| btrfs-raid6-files | 7 |
| btrfs-raid6-three | 7 |
| btrfs-rootdir-lzo | 7 |
| btrfs-rootdir-zlib | 7 |
| btrfs-inv-comp-007-b0 | 6 |
| btrfs-inv-file-003-b0 | 6 |
| btrfs-inv-file-004-b0 | 6 |
| btrfs-inv-file-009-b0 | 6 |
| btrfs-inv-file-010-b0 | 6 |
| btrfs-inv-link-003-b0 | 6 |
| btrfs-inv-link-004-b0 | 6 |
| btrfs-inv-sb-010-b0 | 6 |
| btrfs-inv-symlink-001-b0 | 6 |
| btrfs-inv-tree-008-b0 | 6 |
| btrfs-inv-tree-009-b0 | 6 |
| btrfs-inv-xattr-001-b0 | 6 |
| btrfs-inv-xattr-002-b0 | 6 |
| btrfs-inode-cache | 5 |
| btrfs-inv-dir-015-b0 | 5 |
| btrfs-inv-inode-002-b0 | 5 |
| btrfs-inv-link-001-b0 | 5 |
| btrfs-inv-tree-001-b0 | 5 |
| btrfs-inv-tree-003-b0 | 5 |
| btrfs-inv-tree-007-b0 | 5 |
| btrfs-inv-xattr-003-b0 | 5 |
| btrfs-inv-file-001-b0 | 4 |
| btrfs-inv-log-002-b0 | 4 |
| btrfs-inv-tree-010-b0 | 4 |
| btrfs-one-file | 4 |
| btrfs-inv-sb-005-b0 | 3 |
| btrfs-inv-sb-007-b0 | 2 |
| btrfs-inv-chunk-011-b0 | 1 |
| btrfs-inv-csum-007-b0 | 1 |
| btrfs-inv-dev-004-b0 | 1 |
| btrfs-inv-sb-001-b0 | 1 |
| btrfs-inv-sb-006-b0 | 1 |
| btrfs-inv-sb-008-b0 | 1 |
| btrfs-inv-tree-011-b0 | 1 |

## Uncovered forms with a case rule (the next gap fixtures)

Writer-produced first; each line: id, origin, scope, rule, form.


## Uncovered forms without a case rule (0)

These need a fixture built for them whose log introduces them (or a richer tally).

