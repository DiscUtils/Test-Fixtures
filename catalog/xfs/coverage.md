# xfs coverage report

Forms contained in a fixture against forms listed (catalog/xfs/checklist.tsv, made by tools/corpus/common/checklist.py). `tally`: a fixture's image satisfies the form's tally rule (catalog/xfs/tally-rules.tsv); `claimed`: only a build log introduces it.

**Total: 245 of 245 forms contained (100%).**

## By kind

| | listed | contained | tally | claimed | with a rule | not tallied (`-`) |
|---|---:|---:|---:|---:|---:|---:|
| check | 13 | 13 (100%) | 0 | 13 | 0 | 0 |
| damage | 13 | 13 (100%) | 3 | 10 | 3 | 0 |
| guard | 7 | 7 (100%) | 0 | 7 | 0 | 0 |
| valid | 212 | 212 (100%) | 202 | 10 | 202 | 3 |

## By origin

| | listed | contained | tally | claimed | with a rule | not tallied (`-`) |
|---|---:|---:|---:|---:|---:|---:|
| field-edit | 80 | 80 (100%) | 43 | 37 | 43 | 2 |
| old | 6 | 6 (100%) | 6 | 0 | 6 | 0 |
| writer | 159 | 159 (100%) | 156 | 3 | 156 | 1 |

## By scope

| | listed | contained | tally | claimed | with a rule | not tallied (`-`) |
|---|---:|---:|---:|---:|---:|---:|
| - | 40 | 40 (100%) | 0 | 40 | 0 | 3 |
| object | 115 | 115 (100%) | 115 | 0 | 115 | 0 |
| volume | 90 | 90 (100%) | 90 | 0 | 90 | 0 |

## By area

| | listed | contained | tally | claimed | with a rule | not tallied (`-`) |
|---|---:|---:|---:|---:|---:|---:|
| ACL | 7 | 7 (100%) | 6 | 1 | 6 | 0 |
| AG | 5 | 5 (100%) | 5 | 0 | 5 | 0 |
| DIR | 42 | 42 (100%) | 33 | 9 | 33 | 0 |
| EXTENT | 19 | 19 (100%) | 16 | 3 | 16 | 0 |
| INOBT | 4 | 4 (100%) | 4 | 0 | 4 | 0 |
| INODE | 25 | 25 (100%) | 16 | 9 | 16 | 0 |
| LOG | 63 | 63 (100%) | 58 | 5 | 58 | 2 |
| REALTIME | 8 | 8 (100%) | 7 | 1 | 7 | 0 |
| SPECIAL | 4 | 4 (100%) | 3 | 1 | 3 | 1 |
| SUPER | 26 | 26 (100%) | 20 | 6 | 20 | 0 |
| SYMLINK | 8 | 8 (100%) | 7 | 1 | 7 | 0 |
| XATTR | 30 | 30 (100%) | 26 | 4 | 26 | 0 |
| ZONED | 4 | 4 (100%) | 4 | 0 | 4 | 0 |

## Forms per fixture

| fixture | forms |
|---|---:|
| xfs-val-4k-default | 47 |
| xfs-val-4k-dirty-many | 24 |
| xfs-val-4k-attr-dir | 22 |
| xfs-val-4k-v4 | 18 |
| xfs-val-512-v4 | 17 |
| xfs-grd-extent-016 | 15 |
| xfs-val-1k-huge | 15 |
| xfs-val-4k-dirty | 15 |
| xfs-val-4k-edit-attr | 15 |
| xfs-val-dir-052 | 15 |
| xfs-val-super-032 | 15 |
| xfs-chk-inode-016 | 14 |
| xfs-grd-dir-035 | 14 |
| xfs-grd-dir-046 | 14 |
| xfs-grd-dir-048 | 14 |
| xfs-grd-inode-024 | 14 |
| xfs-grd-xattr-033 | 14 |
| xfs-val-1k-blocks | 14 |
| xfs-val-4k-many-links | 14 |
| xfs-val-4k-plain-forms | 14 |
| xfs-val-ag-009 | 14 |
| xfs-val-inode-027 | 14 |
| xfs-val-super-022 | 14 |
| xfs-chk-acl-007 | 13 |
| xfs-dmg-dir-033 | 13 |
| xfs-dmg-dir-051 | 13 |
| xfs-val-4k-bmap | 13 |
| xfs-val-4k-ci | 13 |
| xfs-val-4k-v4-rt | 13 |
| xfs-val-extent-013 | 13 |
| xfs-chk-extent-025 | 12 |
| xfs-chk-super-026 | 12 |
| xfs-dmg-super-034 | 12 |
| xfs-dmg-xattr-036 | 12 |
| xfs-grd-dir-039 | 12 |
| xfs-val-4k-leftovers | 12 |
| xfs-val-4k-log-append-xattrs | 12 |
| xfs-val-4k-no-parent | 12 |
| xfs-val-dir-018 | 12 |
| xfs-val-inode-019 | 12 |
| xfs-val-xattr-023 | 12 |
| xfs-chk-dir-036 | 11 |
| xfs-chk-dir-044 | 11 |
| xfs-chk-inode-021 | 11 |
| xfs-chk-inode-028 | 11 |
| xfs-chk-inode-029 | 11 |
| xfs-chk-xattr-042 | 11 |
| xfs-dmg-extent-018 | 11 |
| xfs-dmg-symlink-008 | 11 |
| xfs-dmg-xattr-030 | 11 |
| xfs-val-4k-edit-attr-fixed | 11 |
| xfs-val-4k-edit-inode | 11 |
| xfs-val-4k-log-append | 11 |
| xfs-val-4k-log-append-maps | 11 |
| xfs-val-4k-log-append-reuse | 11 |
| xfs-val-4k-rtgroups-odd | 11 |
| xfs-val-dir-053 | 11 |
| xfs-val-inode-020 | 11 |
| xfs-val-inode-030 | 11 |
| xfs-val-realtime-001 | 11 |
| xfs-val-super-006 | 11 |
| xfs-val-super-011 | 11 |
| xfs-chk-super-030 | 10 |
| xfs-val-1k-bmap | 10 |
| xfs-val-4k-dirblk | 10 |
| xfs-val-4k-dirty-small-fields | 10 |
| xfs-val-4k-dirty-wrapped | 10 |
| xfs-val-extent-027 | 10 |
| xfs-val-inode-001 | 10 |
| xfs-val-log-010 | 10 |
| xfs-val-log-011 | 10 |
| xfs-val-log-020 | 10 |
| xfs-val-log-056 | 10 |
| xfs-dmg-log-158 | 9 |
| xfs-val-4k-log-append-rt | 9 |
| xfs-val-4k-upgraded | 9 |
| xfs-val-ag-003 | 9 |
| xfs-val-dir-054 | 9 |
| xfs-val-inobt-003 | 9 |
| xfs-val-inode-015 | 9 |
| xfs-val-log-037 | 9 |
| xfs-val-log-059 | 9 |
| xfs-val-log-062 | 9 |
| xfs-val-super-025 | 9 |
| xfs-val-4k-dirty-32bit | 8 |
| xfs-val-4k-dirty-v4-log1 | 8 |
| xfs-val-4k-log-append-done | 8 |
| xfs-val-4k-quota | 8 |
| xfs-val-4k-zoned-internal | 8 |
| xfs-val-dir-026 | 8 |
| xfs-val-dir-028 | 8 |
| xfs-val-dir-031 | 8 |
| xfs-val-inode-031 | 8 |
| xfs-val-log-012 | 8 |
| xfs-val-log-022 | 8 |
| xfs-val-log-041 | 8 |
| xfs-val-log-055 | 8 |
| xfs-val-log-058 | 8 |
| xfs-val-log-060 | 8 |
| xfs-val-log-064 | 8 |
| xfs-val-realtime-004 | 8 |
| xfs-val-realtime-008 | 8 |
| xfs-val-xattr-025 | 8 |
| xfs-chk-log-070 | 7 |
| xfs-dmg-realtime-010 | 7 |
| xfs-dmg-super-033 | 7 |
| xfs-val-4k-dirty-256k | 7 |
| xfs-val-4k-label12 | 7 |
| xfs-val-4k-stripe | 7 |
| xfs-val-ag-001 | 7 |
| xfs-val-log-017 | 7 |
| xfs-val-log-028 | 7 |
| xfs-val-log-057 | 7 |
| xfs-val-log-065 | 7 |
| xfs-val-log-088 | 7 |
| xfs-val-special-004 | 7 |
| xfs-val-super-005 | 7 |
| xfs-val-super-031 | 7 |
| xfs-val-zoned-002 | 7 |
| xfs-dmg-super-020 | 6 |
| xfs-val-ag-006 | 6 |
| xfs-val-inode-005 | 6 |
| xfs-val-log-001 | 6 |
| xfs-val-log-003 | 6 |
| xfs-val-log-032 | 6 |
| xfs-val-log-061 | 6 |
| xfs-val-log-066 | 6 |
| xfs-val-log-155 | 6 |
| xfs-val-realtime-002 | 6 |
| xfs-val-realtime-003 | 6 |
| xfs-val-realtime-007 | 6 |
| xfs-val-super-012 | 6 |
| xfs-val-super-013 | 6 |
| xfs-val-super-023 | 6 |
| xfs-val-zoned-001 | 6 |
| xfs-dmg-log-084 | 5 |
| xfs-dmg-super-007 | 5 |
| xfs-val-ag-005 | 5 |
| xfs-val-extent-003 | 5 |
| xfs-val-log-002 | 5 |
| xfs-val-log-007 | 5 |
| xfs-val-log-015 | 5 |
| xfs-val-log-016 | 5 |
| xfs-val-log-039 | 5 |
| xfs-val-super-008 | 5 |
| xfs-val-log-005 | 4 |
| xfs-val-log-157 | 4 |
| xfs-val-super-018 | 4 |
| xfs-chk-super-024 | 1 |

## Uncovered forms with a tally rule (the next gap fixtures)

Writer-produced first; each line: id, origin, scope, rule, form.


## Uncovered forms without a tally rule (0)

These need a fixture built for them whose log introduces them (or a richer tally).

