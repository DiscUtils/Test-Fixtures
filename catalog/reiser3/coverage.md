# reiserfs coverage report

Forms contained in a fixture against forms listed (catalog/reiser3/checklist.tsv, made by tools/corpus/common/checklist.py). `tally`: a fixture's image satisfies the form's tally rule (catalog/reiser3/tally-rules.tsv); `claimed`: only a build log introduces it.

**Total: 143 of 143 forms contained (100%).**

## By kind

| | listed | contained | tally | claimed | with a rule | not tallied (`-`) |
|---|---:|---:|---:|---:|---:|---:|
| check | 8 | 8 (100%) | 8 | 0 | 8 | 0 |
| damage | 7 | 7 (100%) | 7 | 0 | 7 | 0 |
| guard | 4 | 4 (100%) | 4 | 0 | 4 | 0 |
| valid | 124 | 124 (100%) | 124 | 0 | 124 | 0 |

## By origin

| | listed | contained | tally | claimed | with a rule | not tallied (`-`) |
|---|---:|---:|---:|---:|---:|---:|
| field-edit | 26 | 26 (100%) | 26 | 0 | 26 | 0 |
| old | 17 | 17 (100%) | 17 | 0 | 17 | 0 |
| writer | 100 | 100 (100%) | 100 | 0 | 100 | 0 |

## By scope

| | listed | contained | tally | claimed | with a rule | not tallied (`-`) |
|---|---:|---:|---:|---:|---:|---:|
| object | 84 | 84 (100%) | 84 | 0 | 84 | 0 |
| volume | 59 | 59 (100%) | 59 | 0 | 59 | 0 |

## By area

| | listed | contained | tally | claimed | with a rule | not tallied (`-`) |
|---|---:|---:|---:|---:|---:|---:|
| ACL | 6 | 6 (100%) | 6 | 0 | 6 | 0 |
| DIR | 12 | 12 (100%) | 12 | 0 | 12 | 0 |
| FILE | 9 | 9 (100%) | 9 | 0 | 9 | 0 |
| JOURNAL | 20 | 20 (100%) | 20 | 0 | 20 | 0 |
| NAME | 15 | 15 (100%) | 15 | 0 | 15 | 0 |
| SPECIAL | 4 | 4 (100%) | 4 | 0 | 4 | 0 |
| STAT | 11 | 11 (100%) | 11 | 0 | 11 | 0 |
| SUPER | 22 | 22 (100%) | 22 | 0 | 22 | 0 |
| SYMLINK | 8 | 8 (100%) | 8 | 0 | 8 | 0 |
| TAIL | 6 | 6 (100%) | 6 | 0 | 6 | 0 |
| TREE | 14 | 14 (100%) | 14 | 0 | 14 | 0 |
| XATTR | 16 | 16 (100%) | 16 | 0 | 16 | 0 |

## Forms per fixture

| fixture | forms |
|---|---:|
| reiser3-val-xattr | 25 |
| reiser3-val-1k | 22 |
| reiser3-val-512 | 17 |
| reiser3-val-files | 17 |
| reiser3-val-names | 17 |
| reiser3-val-special | 16 |
| reiser3-val-split | 16 |
| reiser3-val-truncate-under-way | 14 |
| reiser3-dmg-journal-023 | 13 |
| reiser3-val-symlinks | 13 |
| reiser3-grd-file-010 | 12 |
| reiser3-val-35-many-ids | 12 |
| reiser3-val-converted-padded | 12 |
| reiser3-val-8k | 11 |
| reiser3-val-converted | 11 |
| reiser3-val-edited | 11 |
| reiser3-val-35-old | 10 |
| reiser3-val-tea | 10 |
| reiser3-chk-acl-005 | 9 |
| reiser3-chk-acl-006 | 9 |
| reiser3-val-log-at-10000 | 9 |
| reiser3-val-log-in-log | 9 |
| reiser3-val-log-wraps | 9 |
| reiser3-val-35-long-names | 8 |
| reiser3-val-log-4096 | 8 |
| reiser3-val-log-superblock | 8 |
| reiser3-val-rupasov | 8 |
| reiser3-val-safe-links | 8 |
| reiser3-val-xattr-stale | 8 |
| reiser3-chk-xattr-010 | 7 |
| reiser3-grd-tree-014 | 7 |
| reiser3-grd-xattr-011 | 7 |
| reiser3-val-35-old-layout-log | 7 |
| reiser3-val-35-ten-byte-magic | 7 |
| reiser3-val-36-std | 7 |
| reiser3-val-attrs-no-flag | 7 |
| reiser3-val-delim-stat | 7 |
| reiser3-val-hash-code-0 | 7 |
| reiser3-val-log-1k | 7 |
| reiser3-val-log-first-session | 7 |
| reiser3-val-log-no-commit | 7 |
| reiser3-val-log-outside | 7 |
| reiser3-val-log-repeated | 7 |
| reiser3-val-log-zero-place | 7 |
| reiser3-chk-tree-012 | 6 |
| reiser3-dmg-tree-019 | 6 |
| reiser3-val-35-odd-log | 6 |
| reiser3-val-8gib | 6 |
| reiser3-val-log | 6 |
| reiser3-val-log-data | 6 |
| reiser3-val-log-left-over | 6 |
| reiser3-val-log-params-zero | 6 |
| reiser3-val-power-cut | 6 |
| reiser3-val-xattr-folded | 6 |
| reiser3-val-35-old-layout | 5 |
| reiser3-val-badblocks | 5 |
| reiser3-val-many-subfolders | 5 |
| reiser3-val-safe-link | 5 |
| reiser3-chk-stat-010 | 4 |
| reiser3-dmg-super-018 | 4 |
| reiser3-grd-name-014 | 4 |
| reiser3-val-log-done | 4 |
| reiser3-val-no-xattr-folder | 4 |
| reiser3-val-root-leaf | 4 |
| reiser3-val-version-0 | 4 |
| reiser3-chk-super-022 | 3 |
| reiser3-dmg-journal-005 | 3 |
| reiser3-dmg-journal-007 | 3 |
| reiser3-dmg-super-016 | 3 |
| reiser3-chk-super-005 | 1 |
| reiser3-chk-super-008 | 1 |
| reiser3-dmg-super-011 | 1 |

## Uncovered forms with a tally rule (the next gap fixtures)

Writer-produced first; each line: id, origin, scope, rule, form.


## Uncovered forms without a tally rule (0)

These need a fixture built for them whose log introduces them (or a richer tally).

