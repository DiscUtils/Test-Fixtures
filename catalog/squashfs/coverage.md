# squashfs coverage report

Forms contained in a fixture against forms listed (catalog/squashfs/checklist.tsv, made by tools/corpus/common/checklist.py). `tally`: a fixture's image satisfies the form's tally rule (catalog/squashfs/tally-rules.tsv); `claimed`: only a build log introduces it.

**Total: 177 of 177 forms contained (100%).**

## By kind

| | listed | contained | tally | claimed | with a rule | not tallied (`-`) |
|---|---:|---:|---:|---:|---:|---:|
| check | 8 | 8 (100%) | 2 | 6 | 2 | 6 |
| damage | 3 | 3 (100%) | 2 | 1 | 2 | 1 |
| guard | 35 | 35 (100%) | 2 | 33 | 2 | 33 |
| valid | 131 | 131 (100%) | 131 | 0 | 131 | 0 |

## By origin

| | listed | contained | tally | claimed | with a rule | not tallied (`-`) |
|---|---:|---:|---:|---:|---:|---:|
| field-edit | 61 | 61 (100%) | 21 | 40 | 21 | 40 |
| old | 1 | 1 (100%) | 1 | 0 | 1 | 0 |
| writer | 115 | 115 (100%) | 115 | 0 | 115 | 0 |

## By scope

| | listed | contained | tally | claimed | with a rule | not tallied (`-`) |
|---|---:|---:|---:|---:|---:|---:|
| - | 40 | 40 (100%) | 0 | 40 | 0 | 40 |
| object | 94 | 94 (100%) | 94 | 0 | 94 | 0 |
| volume | 43 | 43 (100%) | 43 | 0 | 43 | 0 |

## By area

| | listed | contained | tally | claimed | with a rule | not tallied (`-`) |
|---|---:|---:|---:|---:|---:|---:|
| COMPRESS | 15 | 15 (100%) | 12 | 3 | 12 | 3 |
| DIR | 25 | 25 (100%) | 17 | 8 | 17 | 8 |
| FILE | 22 | 22 (100%) | 16 | 6 | 16 | 6 |
| FRAG | 11 | 11 (100%) | 7 | 4 | 7 | 4 |
| INODE | 17 | 17 (100%) | 13 | 4 | 13 | 4 |
| META | 10 | 10 (100%) | 9 | 1 | 9 | 1 |
| NAME | 10 | 10 (100%) | 10 | 0 | 10 | 0 |
| OWNER | 11 | 11 (100%) | 7 | 4 | 7 | 4 |
| SPECIAL | 8 | 8 (100%) | 8 | 0 | 8 | 0 |
| SUPER | 14 | 14 (100%) | 9 | 5 | 9 | 5 |
| SYMLINK | 9 | 9 (100%) | 9 | 0 | 9 | 0 |
| XATTR | 25 | 25 (100%) | 20 | 5 | 20 | 5 |

## Forms per fixture

| fixture | forms |
|---|---:|
| squashfs-val-dir-011 | 18 |
| squashfs-val-topic-inodes | 18 |
| squashfs-val-topic-links-names | 18 |
| squashfs-val-dir-001 | 16 |
| squashfs-grd-dir-021 | 15 |
| squashfs-grd-dir-026 | 14 |
| squashfs-val-zeros-4g | 14 |
| squashfs-grd-dir-018 | 13 |
| squashfs-val-blocks-4096 | 13 |
| squashfs-val-dir-002 | 13 |
| squashfs-val-file-017 | 13 |
| squashfs-val-topic-special-files | 13 |
| squashfs-val-file-003 | 12 |
| squashfs-val-meta-004 | 11 |
| squashfs-val-owner-003 | 11 |
| squashfs-val-owner-007 | 11 |
| squashfs-grd-meta-009 | 10 |
| squashfs-grd-owner-015 | 10 |
| squashfs-val-dir-003 | 10 |
| squashfs-val-dir-006 | 10 |
| squashfs-val-owner-001 | 10 |
| squashfs-val-owner-002 | 10 |
| squashfs-val-owner-005 | 10 |
| squashfs-val-super-007 | 10 |
| squashfs-val-topic-holes | 10 |
| squashfs-val-xattr-006 | 10 |
| squashfs-val-xattr-008 | 10 |
| squashfs-grd-dir-027 | 9 |
| squashfs-grd-inode-015 | 9 |
| squashfs-grd-xattr-033 | 9 |
| squashfs-val-compress-009 | 9 |
| squashfs-val-dir-004 | 9 |
| squashfs-val-dir-015 | 9 |
| squashfs-val-meta-011 | 9 |
| squashfs-val-shared-5 | 9 |
| squashfs-val-v5 | 9 |
| squashfs-val-xattr-007 | 9 |
| squashfs-dmg-frag-009 | 8 |
| squashfs-grd-dir-019 | 8 |
| squashfs-grd-inode-017 | 8 |
| squashfs-grd-owner-010 | 8 |
| squashfs-grd-super-003 | 8 |
| squashfs-grd-xattr-027 | 8 |
| squashfs-grd-xattr-028 | 8 |
| squashfs-grd-xattr-029 | 8 |
| squashfs-grd-xattr-035 | 8 |
| squashfs-val-dir-012 | 8 |
| squashfs-val-dir-016 | 8 |
| squashfs-val-file-002 | 8 |
| squashfs-val-file-011 | 8 |
| squashfs-val-inode-010 | 8 |
| squashfs-val-meta-005 | 8 |
| squashfs-val-shared-3 | 8 |
| squashfs-val-super-008 | 8 |
| squashfs-val-v1-3 | 8 |
| squashfs-val-v2-3 | 8 |
| squashfs-val-v4 | 8 |
| squashfs-val-xattr-004 | 8 |
| squashfs-val-xattr-015 | 8 |
| squashfs-chk-dir-008 | 7 |
| squashfs-chk-inode-016 | 7 |
| squashfs-chk-xattr-001 | 7 |
| squashfs-dmg-name-008 | 7 |
| squashfs-grd-dir-017 | 7 |
| squashfs-grd-dir-024 | 7 |
| squashfs-grd-file-025 | 7 |
| squashfs-grd-frag-011 | 7 |
| squashfs-grd-inode-018 | 7 |
| squashfs-grd-owner-009 | 7 |
| squashfs-val-compress-003 | 7 |
| squashfs-val-compress-015 | 7 |
| squashfs-val-dir-013 | 7 |
| squashfs-val-dir-014 | 7 |
| squashfs-val-file-012 | 7 |
| squashfs-val-frag-003 | 7 |
| squashfs-val-inode-005 | 7 |
| squashfs-val-meta-002 | 7 |
| squashfs-val-meta-007 | 7 |
| squashfs-val-meta-010 | 7 |
| squashfs-val-owner-004 | 7 |
| squashfs-val-shared-4 | 7 |
| squashfs-val-special-001 | 7 |
| squashfs-val-special-002 | 7 |
| squashfs-val-special-003 | 7 |
| squashfs-val-special-004 | 7 |
| squashfs-val-super-005 | 7 |
| squashfs-val-super-006 | 7 |
| squashfs-val-super-009 | 7 |
| squashfs-val-symlink-006 | 7 |
| squashfs-val-symlink-008 | 7 |
| squashfs-val-v1-4 | 7 |
| squashfs-val-v1-7 | 7 |
| squashfs-val-v3-3 | 7 |
| squashfs-val-xattr-002 | 7 |
| squashfs-val-xattr-009 | 7 |
| squashfs-val-xattr-010 | 7 |
| squashfs-val-xattr-011 | 7 |
| squashfs-val-xattr-017 | 7 |
| squashfs-val-xattr-018 | 7 |
| squashfs-chk-compress-010 | 6 |
| squashfs-chk-super-011 | 6 |
| squashfs-grd-compress-012 | 6 |
| squashfs-grd-dir-022 | 6 |
| squashfs-grd-file-019 | 6 |
| squashfs-grd-file-022 | 6 |
| squashfs-grd-file-023 | 6 |
| squashfs-grd-frag-010 | 6 |
| squashfs-grd-frag-016 | 6 |
| squashfs-val-compress-004 | 6 |
| squashfs-val-compress-006 | 6 |
| squashfs-val-dir-005 | 6 |
| squashfs-val-file-004 | 6 |
| squashfs-val-file-008 | 6 |
| squashfs-val-file-013 | 6 |
| squashfs-val-frag-004 | 6 |
| squashfs-val-inode-006 | 6 |
| squashfs-val-inode-011 | 6 |
| squashfs-val-meta-003 | 6 |
| squashfs-val-meta-006 | 6 |
| squashfs-val-name-001 | 6 |
| squashfs-val-name-003 | 6 |
| squashfs-val-owner-008 | 6 |
| squashfs-val-super-001 | 6 |
| squashfs-val-super-004 | 6 |
| squashfs-val-symlink-011 | 6 |
| squashfs-val-xattr-012 | 6 |
| squashfs-val-xattr-014 | 6 |
| squashfs-val-xattr-016 | 6 |
| squashfs-val-xattr-019 | 6 |
| squashfs-chk-compress-011 | 5 |
| squashfs-grd-dir-020 | 5 |
| squashfs-grd-file-018 | 5 |
| squashfs-grd-file-021 | 5 |
| squashfs-grd-frag-014 | 5 |
| squashfs-grd-owner-011 | 5 |
| squashfs-grd-super-013 | 5 |
| squashfs-val-compress-001 | 5 |
| squashfs-val-compress-005 | 5 |
| squashfs-val-file-009 | 5 |
| squashfs-val-frag-001 | 5 |
| squashfs-val-frag-002 | 5 |
| squashfs-val-inode-004 | 5 |
| squashfs-val-name-005 | 5 |
| squashfs-val-shared | 5 |
| squashfs-val-shared-2 | 5 |
| squashfs-val-symlink-010 | 5 |
| squashfs-val-v1 | 5 |
| squashfs-val-v1-2 | 5 |
| squashfs-val-v1-6 | 5 |
| squashfs-val-v2 | 5 |
| squashfs-val-v2-2 | 5 |
| squashfs-val-v3 | 5 |
| squashfs-val-v3-2 | 5 |
| squashfs-val-xattr-005 | 5 |
| squashfs-val-xattr-013 | 5 |
| squashfs-chk-super-016 | 4 |
| squashfs-val-file-001 | 4 |
| squashfs-val-meta-001 | 4 |
| squashfs-val-v1-5 | 4 |
| squashfs-dmg-super-015 | 3 |
| squashfs-val-super-002 | 3 |
| squashfs-val-symlink-002 | 3 |
| squashfs-chk-super-010 | 1 |

## Uncovered forms with a tally rule (the next gap fixtures)

Writer-produced first; each line: id, origin, scope, rule, form.


## Uncovered forms without a tally rule (0)

These need a fixture built for them whose log introduces them (or a richer tally).

