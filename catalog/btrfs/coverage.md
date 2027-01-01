# btrfs coverage report

Forms contained in a fixture against forms listed (catalog/btrfs/checklist.tsv, made by tools/corpus/common/checklist.py). `tally`: a fixture's image satisfies the form's tally rule (catalog/btrfs/tally-rules.tsv); `claimed`: only a build log introduces it.

**Total: 229 of 229 forms contained (100%).**

## By kind

| | listed | contained | tally | claimed | with a rule | not tallied (`-`) |
|---|---:|---:|---:|---:|---:|---:|
| check | 15 | 15 (100%) | 15 | 0 | 15 | 0 |
| damage | 21 | 21 (100%) | 21 | 0 | 21 | 0 |
| guard | 1 | 1 (100%) | 1 | 0 | 1 | 0 |
| valid | 192 | 192 (100%) | 192 | 0 | 192 | 0 |

## By origin

| | listed | contained | tally | claimed | with a rule | not tallied (`-`) |
|---|---:|---:|---:|---:|---:|---:|
| field-edit | 56 | 56 (100%) | 56 | 0 | 56 | 0 |
| old | 5 | 5 (100%) | 5 | 0 | 5 | 0 |
| writer | 168 | 168 (100%) | 168 | 0 | 168 | 0 |

## By scope

| | listed | contained | tally | claimed | with a rule | not tallied (`-`) |
|---|---:|---:|---:|---:|---:|---:|
| object | 125 | 125 (100%) | 125 | 0 | 125 | 0 |
| volume | 104 | 104 (100%) | 104 | 0 | 104 | 0 |

## By area

| | listed | contained | tally | claimed | with a rule | not tallied (`-`) |
|---|---:|---:|---:|---:|---:|---:|
| CHUNK | 12 | 12 (100%) | 12 | 0 | 12 | 0 |
| COMPRESS | 13 | 13 (100%) | 13 | 0 | 13 | 0 |
| CSUM | 14 | 14 (100%) | 14 | 0 | 14 | 0 |
| DEVICE | 21 | 21 (100%) | 21 | 0 | 21 | 0 |
| DIR | 17 | 17 (100%) | 17 | 0 | 17 | 0 |
| EXTENT | 16 | 16 (100%) | 16 | 0 | 16 | 0 |
| INODE | 18 | 18 (100%) | 18 | 0 | 18 | 0 |
| LINK | 6 | 6 (100%) | 6 | 0 | 6 | 0 |
| LOG | 21 | 21 (100%) | 21 | 0 | 21 | 0 |
| RAID | 22 | 22 (100%) | 22 | 0 | 22 | 0 |
| SPACE | 4 | 4 (100%) | 4 | 0 | 4 | 0 |
| SUBVOL | 16 | 16 (100%) | 16 | 0 | 16 | 0 |
| SUPER | 15 | 15 (100%) | 15 | 0 | 15 | 0 |
| SYMLINK | 7 | 7 (100%) | 7 | 0 | 7 | 0 |
| TREE | 13 | 13 (100%) | 13 | 0 | 13 | 0 |
| VERITY | 2 | 2 (100%) | 2 | 0 | 2 | 0 |
| XATTR | 12 | 12 (100%) | 12 | 0 | 12 | 0 |

## Forms per fixture

| fixture | forms |
|---|---:|
| btrfs-val-files-plain | 52 |
| btrfs-val-forms-edited | 26 |
| btrfs-val-log-names | 25 |
| btrfs-val-subvolumes-nested | 24 |
| btrfs-val-compressed-kinds | 21 |
| btrfs-val-log-files | 18 |
| btrfs-val-tree-010 | 18 |
| btrfs-val-extent-013 | 15 |
| btrfs-val-nodes-4k | 14 |
| btrfs-val-subvolumes-edited | 14 |
| btrfs-dmg-raid-012 | 12 |
| btrfs-dmg-raid-013 | 12 |
| btrfs-dmg-raid-014 | 12 |
| btrfs-dmg-raid-015 | 12 |
| btrfs-val-large-items | 12 |
| btrfs-val-raid0-files | 12 |
| btrfs-val-shared-extents | 12 |
| btrfs-val-super-edited | 12 |
| btrfs-dmg-compress-014 | 11 |
| btrfs-dmg-device-017 | 11 |
| btrfs-dmg-tree-012 | 11 |
| btrfs-dmg-tree-013 | 11 |
| btrfs-val-balanced-high | 11 |
| btrfs-val-chunk-002 | 11 |
| btrfs-val-space-004 | 11 |
| btrfs-val-sprout-chain | 11 |
| btrfs-dmg-csum-011 | 10 |
| btrfs-dmg-device-021 | 10 |
| btrfs-dmg-raid-020 | 10 |
| btrfs-val-chunk-010 | 10 |
| btrfs-val-device-003 | 10 |
| btrfs-val-device-004 | 10 |
| btrfs-val-device-006 | 10 |
| btrfs-val-device-016 | 10 |
| btrfs-val-device-018 | 10 |
| btrfs-val-holes-explicit | 10 |
| btrfs-val-raid-016 | 10 |
| btrfs-val-raid-017 | 10 |
| btrfs-val-raid-018 | 10 |
| btrfs-val-raid-021 | 10 |
| btrfs-val-raid-022 | 10 |
| btrfs-val-raid6-missing | 10 |
| btrfs-val-verity-files | 10 |
| btrfs-chk-chunk-013 | 9 |
| btrfs-chk-csum-010 | 9 |
| btrfs-chk-subvol-024 | 9 |
| btrfs-val-chunk-011 | 9 |
| btrfs-val-device-005 | 9 |
| btrfs-val-device-007 | 9 |
| btrfs-val-device-010 | 9 |
| btrfs-val-device-011 | 9 |
| btrfs-val-device-015 | 9 |
| btrfs-val-device-020 | 9 |
| btrfs-val-dir-021 | 9 |
| btrfs-val-log-edited | 9 |
| btrfs-val-raid-001 | 9 |
| btrfs-val-raid-006 | 9 |
| btrfs-val-raid-011 | 9 |
| btrfs-val-raid6-three-missing | 9 |
| btrfs-val-super-003 | 9 |
| btrfs-chk-csum-012 | 8 |
| btrfs-chk-super-013 | 8 |
| btrfs-chk-super-014 | 8 |
| btrfs-dmg-csum-014 | 8 |
| btrfs-dmg-device-014 | 8 |
| btrfs-dmg-dir-017 | 8 |
| btrfs-val-chunk-003 | 8 |
| btrfs-val-chunk-005 | 8 |
| btrfs-val-chunk-007 | 8 |
| btrfs-val-device-002 | 8 |
| btrfs-val-device-008 | 8 |
| btrfs-val-device-019 | 8 |
| btrfs-val-log-large | 8 |
| btrfs-val-mixed-small | 8 |
| btrfs-val-raid0-one | 8 |
| btrfs-val-space-003 | 8 |
| btrfs-val-space-005 | 8 |
| btrfs-chk-dir-013 | 7 |
| btrfs-chk-dir-016 | 7 |
| btrfs-chk-inode-016 | 7 |
| btrfs-chk-xattr-013 | 7 |
| btrfs-dmg-device-022 | 7 |
| btrfs-dmg-inode-018 | 7 |
| btrfs-dmg-super-001 | 7 |
| btrfs-grd-dir-020 | 7 |
| btrfs-val-compress-012 | 7 |
| btrfs-val-csum-002 | 7 |
| btrfs-val-csum-003 | 7 |
| btrfs-val-csum-004 | 7 |
| btrfs-val-log-020 | 7 |
| btrfs-val-raid-007 | 7 |
| btrfs-val-raid-008 | 7 |
| btrfs-val-raid-009 | 7 |
| btrfs-val-raid-010 | 7 |
| btrfs-val-raid1-files | 7 |
| btrfs-val-rootdir-lzo | 7 |
| btrfs-chk-extent-017 | 6 |
| btrfs-chk-inode-019 | 6 |
| btrfs-chk-xattr-010 | 6 |
| btrfs-dmg-super-017 | 6 |
| btrfs-dmg-symlink-007 | 6 |
| btrfs-dmg-xattr-012 | 5 |
| btrfs-val-inode-015 | 5 |
| btrfs-dmg-extent-015 | 4 |
| btrfs-val-one-file | 4 |
| btrfs-chk-csum-015 | 1 |
| btrfs-chk-super-012 | 1 |

## Uncovered forms with a tally rule (the next gap fixtures)

Writer-produced first; each line: id, origin, scope, rule, form.


## Uncovered forms without a tally rule (0)

These need a fixture built for them whose log introduces them (or a richer tally).

