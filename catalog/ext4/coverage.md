# ext4 coverage report

Forms contained in a fixture against forms listed (catalog/ext4/checklist.tsv, made by tools/corpus/common/checklist.py). `tally`: a fixture's image satisfies the form's tally rule (catalog/ext4/tally-rules.tsv); `claimed`: only a build log introduces it.

**Total: 442 of 442 forms contained (100%).**

## By kind

| | listed | contained | tally | claimed | with a rule | not tallied (`-`) |
|---|---:|---:|---:|---:|---:|---:|
| check | 28 | 28 (100%) | 2 | 26 | 2 | 26 |
| damage | 13 | 13 (100%) | 3 | 10 | 3 | 10 |
| guard | 18 | 18 (100%) | 1 | 17 | 1 | 16 |
| valid | 383 | 383 (100%) | 259 | 124 | 259 | 124 |

## By origin

| | listed | contained | tally | claimed | with a rule | not tallied (`-`) |
|---|---:|---:|---:|---:|---:|---:|
| field-edit | 121 | 121 (100%) | 25 | 96 | 25 | 95 |
| foreign | 1 | 1 (100%) | 1 | 0 | 1 | 0 |
| old | 17 | 17 (100%) | 5 | 12 | 5 | 12 |
| writer | 303 | 303 (100%) | 234 | 69 | 234 | 69 |

## By scope

| | listed | contained | tally | claimed | with a rule | not tallied (`-`) |
|---|---:|---:|---:|---:|---:|---:|
| - | 177 | 177 (100%) | 0 | 177 | 0 | 176 |
| object | 191 | 191 (100%) | 191 | 0 | 191 | 0 |
| volume | 74 | 74 (100%) | 74 | 0 | 74 | 0 |

## By area

| | listed | contained | tally | claimed | with a rule | not tallied (`-`) |
|---|---:|---:|---:|---:|---:|---:|
| ACL | 6 | 6 (100%) | 4 | 2 | 4 | 2 |
| BLOCKMAP | 15 | 15 (100%) | 13 | 2 | 13 | 2 |
| CASEFOLD | 13 | 13 (100%) | 10 | 3 | 10 | 3 |
| CRYPT | 27 | 27 (100%) | 20 | 7 | 20 | 7 |
| CSUM | 18 | 18 (100%) | 13 | 5 | 13 | 5 |
| DIR | 25 | 25 (100%) | 8 | 17 | 8 | 17 |
| EXTENT | 26 | 26 (100%) | 14 | 12 | 14 | 12 |
| FASTCOMMIT | 40 | 40 (100%) | 5 | 35 | 5 | 35 |
| GROUP | 33 | 33 (100%) | 22 | 11 | 22 | 10 |
| HTREE | 27 | 27 (100%) | 15 | 12 | 15 | 12 |
| INLINE | 11 | 11 (100%) | 10 | 1 | 10 | 1 |
| INODE | 32 | 32 (100%) | 25 | 7 | 25 | 7 |
| JOURNAL | 55 | 55 (100%) | 23 | 32 | 23 | 32 |
| LINK | 6 | 6 (100%) | 2 | 4 | 2 | 4 |
| NAME | 7 | 7 (100%) | 7 | 0 | 7 | 0 |
| SPECIAL | 4 | 4 (100%) | 3 | 1 | 3 | 1 |
| SUPER | 22 | 22 (100%) | 16 | 6 | 16 | 6 |
| SYMLINK | 18 | 18 (100%) | 15 | 3 | 15 | 3 |
| TIME | 7 | 7 (100%) | 6 | 1 | 6 | 1 |
| VERITY | 17 | 17 (100%) | 13 | 4 | 13 | 4 |
| XATTR | 33 | 33 (100%) | 21 | 12 | 21 | 12 |

## Forms per fixture

| fixture | forms |
|---|---:|
| ext4-val-4k-default | 77 |
| ext4-chk-extent-034 | 74 |
| ext4-chk-inode-031 | 74 |
| ext4-chk-xattr-030 | 74 |
| ext4-chk-xattr-040 | 74 |
| ext4-val-csum-016 | 74 |
| ext4-val-extent-037 | 74 |
| ext4-val-group-029 | 74 |
| ext4-val-inode-030 | 74 |
| ext4-val-group-034 | 73 |
| ext4-chk-crypt-027 | 59 |
| ext4-chk-crypt-031 | 59 |
| ext4-val-4k-encrypt | 59 |
| ext4-val-4k-encrypt-unlocked | 59 |
| ext4-val-4k-casefold-encrypt | 55 |
| ext4-val-4k-casefold-encrypt-unlocked | 55 |
| ext4-val-htree-015 | 49 |
| ext4-val-4k-casefold-crypt-wide | 43 |
| ext4-val-4k-casefold-crypt-wide-unlocked | 42 |
| ext4-val-verity-011 | 42 |
| ext4-val-verity-011-unlocked | 42 |
| ext4-val-4k-kernel-4-19 | 39 |
| ext4-val-crypt-002 | 39 |
| ext4-val-crypt-002-unlocked | 39 |
| ext4-val-4k-edit-xattr | 38 |
| ext4-dmg-fastcommit-028 | 37 |
| ext4-val-4k-casefold-htree | 37 |
| ext4-val-4k-inline | 37 |
| ext4-val-crypt-001 | 37 |
| ext4-val-crypt-022 | 37 |
| ext4-val-crypt-022-unlocked | 37 |
| ext4-val-verity-014 | 36 |
| ext4-chk-verity-019 | 35 |
| ext4-chk-verity-020 | 35 |
| ext4-grd-verity-018 | 35 |
| ext4-val-1k-tree-shapes | 35 |
| ext4-val-4k-odd-links-attributes | 35 |
| ext4-val-crypt-014 | 35 |
| ext4-val-crypt-014-unlocked | 35 |
| ext4-val-crypt-023 | 35 |
| ext4-val-crypt-023-unlocked | 35 |
| ext4-val-crypt-025 | 35 |
| ext4-val-crypt-025-unlocked | 35 |
| ext4-val-1k-journal-dev-dirty-wrap | 34 |
| ext4-val-4k-blockmap | 34 |
| ext4-val-4k-casefold | 34 |
| ext4-val-4k-ea-inode | 34 |
| ext4-val-4k-edit-inode | 34 |
| ext4-val-4k-verity | 34 |
| ext4-val-casefold-015 | 34 |
| ext4-val-crypt-015 | 34 |
| ext4-val-crypt-015-unlocked | 34 |
| ext4-val-dir-014 | 34 |
| ext4-val-dir-014-unlocked | 34 |
| ext4-val-casefold-007 | 33 |
| ext4-val-verity-015 | 33 |
| ext4-val-4k-kernel-5-10-fast-commit | 32 |
| ext4-val-link-002 | 32 |
| ext4-val-symlink-013 | 32 |
| ext4-chk-htree-024 | 31 |
| ext4-grd-htree-028 | 31 |
| ext4-val-htree-001 | 31 |
| ext4-val-inline-012 | 31 |
| ext4-val-4k-huge | 30 |
| ext4-val-symlink-019 | 30 |
| ext4-val-1k-blockmap-64bit | 29 |
| ext4-val-1k-blockmap-max | 29 |
| ext4-val-4k-blockmap-max-size | 29 |
| ext4-val-4k-e2fsprogs-1-43 | 29 |
| ext4-val-4k-state-recovery | 29 |
| ext4-val-4k-state-recovery-more | 29 |
| ext4-val-htree-008 | 29 |
| ext4-chk-journal-057 | 28 |
| ext4-grd-dir-017 | 28 |
| ext4-grd-dir-018 | 28 |
| ext4-grd-dir-020 | 28 |
| ext4-grd-journal-065 | 28 |
| ext4-val-1k-blocks | 28 |
| ext4-val-4k-ea-odd-entries | 28 |
| ext4-val-4k-fast-commit-wrap | 28 |
| ext4-val-4k-kernel-5-10 | 28 |
| ext4-val-4k-verity-levels-salt | 28 |
| ext4-val-dir-019 | 28 |
| ext4-val-dir-023 | 28 |
| ext4-val-dir-024 | 28 |
| ext4-chk-csum-017 | 27 |
| ext4-chk-xattr-038 | 27 |
| ext4-chk-xattr-039 | 27 |
| ext4-val-4k-fast-commit-inode-shapes | 27 |
| ext4-val-4k-fast-commit-replay | 27 |
| ext4-val-4k-journal-dev | 27 |
| ext4-val-4k-no-csum | 27 |
| ext4-val-blockmap-009 | 27 |
| ext4-val-fastcommit-033 | 27 |
| ext4-val-group-024 | 27 |
| ext4-val-inline-010 | 27 |
| ext4-val-inline-011 | 27 |
| ext4-val-journal-025 | 27 |
| ext4-val-super-024 | 27 |
| ext4-val-xattr-013 | 27 |
| ext4-val-xattr-046 | 27 |
| ext4-chk-htree-027 | 26 |
| ext4-dmg-link-007 | 26 |
| ext4-grd-blockmap-016 | 26 |
| ext4-val-4k-ea-inode-i128 | 26 |
| ext4-val-4k-extent-tail-root | 26 |
| ext4-val-4k-fc-record-details | 26 |
| ext4-val-4k-inode128 | 26 |
| ext4-val-4k-odd-super-values | 26 |
| ext4-val-4k-verity-signed | 26 |
| ext4-val-crypt-019 | 26 |
| ext4-val-fastcommit-021 | 26 |
| ext4-val-fastcommit-032 | 26 |
| ext4-val-fastcommit-049 | 26 |
| ext4-val-htree-007 | 26 |
| ext4-val-htree-011 | 26 |
| ext4-val-htree-019 | 26 |
| ext4-val-htree-020 | 26 |
| ext4-val-htree-021 | 26 |
| ext4-val-htree-022 | 26 |
| ext4-val-htree-023 | 26 |
| ext4-val-inode-016 | 26 |
| ext4-val-journal-042 | 26 |
| ext4-val-1k-journal-revoke-visible | 25 |
| ext4-val-fastcommit-006 | 25 |
| ext4-val-fastcommit-019 | 25 |
| ext4-val-fastcommit-050 | 25 |
| ext4-val-journal-044 | 25 |
| ext4-chk-csum-015 | 24 |
| ext4-chk-group-036 | 24 |
| ext4-dmg-htree-017 | 24 |
| ext4-dmg-symlink-011 | 24 |
| ext4-val-4k-fc-default-area | 24 |
| ext4-val-4k-hurd | 24 |
| ext4-val-4k-journal-edit | 24 |
| ext4-val-4k-kernel-2-6-28 | 24 |
| ext4-val-4k-symlink-absolute | 24 |
| ext4-val-acl-007 | 24 |
| ext4-val-fastcommit-048 | 24 |
| ext4-val-group-006 | 24 |
| ext4-val-group-013 | 24 |
| ext4-val-group-043 | 24 |
| ext4-val-htree-018 | 24 |
| ext4-val-inline-009 | 24 |
| ext4-val-inode-008 | 24 |
| ext4-val-journal-001 | 24 |
| ext4-val-journal-027 | 24 |
| ext4-val-journal-043 | 24 |
| ext4-val-journal-073 | 24 |
| ext4-val-super-012 | 24 |
| ext4-val-xattr-020 | 24 |
| ext4-chk-fastcommit-041 | 23 |
| ext4-chk-fastcommit-043 | 23 |
| ext4-chk-fastcommit-044 | 23 |
| ext4-dmg-csum-011 | 23 |
| ext4-dmg-fastcommit-018 | 23 |
| ext4-grd-extent-030 | 23 |
| ext4-grd-extent-032 | 23 |
| ext4-val-4k-ext3 | 23 |
| ext4-val-4k-journal-debugfs-more | 23 |
| ext4-val-4k-journal-revoke-counts | 23 |
| ext4-val-4k-no-64bit | 23 |
| ext4-val-extent-005 | 23 |
| ext4-val-extent-017 | 23 |
| ext4-val-fastcommit-016 | 23 |
| ext4-val-fastcommit-037 | 23 |
| ext4-val-group-014 | 23 |
| ext4-val-htree-012 | 23 |
| ext4-val-htree-013 | 23 |
| ext4-val-inode-003 | 23 |
| ext4-val-inode-027 | 23 |
| ext4-val-journal-020 | 23 |
| ext4-val-journal-032 | 23 |
| ext4-val-journal-048 | 23 |
| ext4-val-journal-052 | 23 |
| ext4-val-journal-078 | 23 |
| ext4-val-super-002 | 23 |
| ext4-val-symlink-021 | 23 |
| ext4-chk-super-025 | 22 |
| ext4-dmg-group-032 | 22 |
| ext4-dmg-htree-031 | 22 |
| ext4-dmg-xattr-047 | 22 |
| ext4-grd-inode-029 | 22 |
| ext4-val-1k-desc-size-128 | 22 |
| ext4-val-4k-convert-features-off | 22 |
| ext4-val-4k-max-file | 22 |
| ext4-val-blockmap-006 | 22 |
| ext4-val-csum-013 | 22 |
| ext4-val-dir-001 | 22 |
| ext4-val-fastcommit-001 | 22 |
| ext4-val-fastcommit-008 | 22 |
| ext4-val-fastcommit-010 | 22 |
| ext4-val-fastcommit-023 | 22 |
| ext4-val-fastcommit-051 | 22 |
| ext4-val-group-012 | 22 |
| ext4-val-group-023 | 22 |
| ext4-val-inode-015 | 22 |
| ext4-val-inode-019 | 22 |
| ext4-val-journal-015 | 22 |
| ext4-val-journal-072 | 22 |
| ext4-val-super-003 | 22 |
| ext4-val-super-011 | 22 |
| ext4-chk-dir-022 | 21 |
| ext4-chk-journal-058 | 21 |
| ext4-chk-journal-079 | 21 |
| ext4-chk-journal-080 | 21 |
| ext4-chk-journal-081 | 21 |
| ext4-dmg-link-003 | 21 |
| ext4-val-4k-casefold-nofallback | 21 |
| ext4-val-4k-journal-v2-dirty | 21 |
| ext4-val-csum-005 | 21 |
| ext4-val-csum-006 | 21 |
| ext4-val-csum-018 | 21 |
| ext4-val-extent-035 | 21 |
| ext4-val-group-016 | 21 |
| ext4-val-group-017 | 21 |
| ext4-val-group-026 | 21 |
| ext4-val-group-042 | 21 |
| ext4-val-inode-012 | 21 |
| ext4-val-inode-017 | 21 |
| ext4-val-inode-035 | 21 |
| ext4-val-inode-036 | 21 |
| ext4-val-journal-023 | 21 |
| ext4-val-journal-034 | 21 |
| ext4-val-journal-041 | 21 |
| ext4-val-journal-047 | 21 |
| ext4-val-journal-076 | 21 |
| ext4-val-journal-083 | 21 |
| ext4-val-super-005 | 21 |
| ext4-val-super-010 | 21 |
| ext4-val-super-023 | 21 |
| ext4-val-xattr-024 | 21 |
| ext4-val-xattr-028 | 21 |
| ext4-val-xattr-034 | 21 |
| ext4-grd-extent-028 | 20 |
| ext4-grd-inode-032 | 20 |
| ext4-grd-xattr-041 | 20 |
| ext4-val-dir-003 | 20 |
| ext4-val-dir-010 | 20 |
| ext4-val-fastcommit-024 | 20 |
| ext4-val-fastcommit-026 | 20 |
| ext4-val-fastcommit-027 | 20 |
| ext4-val-group-002 | 20 |
| ext4-val-group-015 | 20 |
| ext4-val-journal-005 | 20 |
| ext4-val-journal-051 | 20 |
| ext4-val-journal-084 | 20 |
| ext4-val-super-001 | 20 |
| ext4-val-super-020 | 20 |
| ext4-chk-journal-082 | 19 |
| ext4-dmg-acl-004 | 19 |
| ext4-dmg-dir-015 | 19 |
| ext4-grd-symlink-018 | 19 |
| ext4-val-group-010 | 19 |
| ext4-val-journal-002 | 19 |
| ext4-val-journal-067 | 19 |
| ext4-val-journal-074 | 19 |
| ext4-val-journal-075 | 19 |
| ext4-val-super-004 | 19 |
| ext4-val-super-007 | 19 |
| ext4-val-super-013 | 19 |
| ext4-grd-dir-016 | 18 |
| ext4-val-4k-jcsum-v1-crash | 18 |
| ext4-val-4k-journal-checksum-v1 | 18 |
| ext4-val-csum-002 | 18 |
| ext4-val-csum-014 | 18 |
| ext4-val-dir-021 | 18 |
| ext4-val-dir-025 | 18 |
| ext4-val-extent-001 | 18 |
| ext4-val-group-044 | 18 |
| ext4-val-journal-071 | 18 |
| ext4-val-journal-077 | 18 |
| ext4-val-super-009 | 18 |
| ext4-val-1k-stale-inode-table | 17 |
| ext4-val-dir-009 | 17 |
| ext4-val-dir-011 | 17 |
| ext4-val-extent-008 | 17 |
| ext4-val-group-005 | 17 |
| ext4-val-group-008 | 17 |
| ext4-dmg-link-005 | 16 |
| ext4-grd-link-006 | 16 |
| ext4-grd-group-035 | 15 |
| ext4-grd-group-040 | 15 |
| ext4-val-group-007 | 15 |
| ext4-val-super-017 | 15 |
| ext4-val-csum-003 | 12 |
| ext4-val-super-018 | 12 |
| ext4-chk-super-022 | 6 |
| ext4-chk-super-021 | 5 |

## Uncovered forms with a tally rule (the next gap fixtures)

Writer-produced first; each line: id, origin, scope, rule, form.


## Uncovered forms without a tally rule (0)

These need a fixture built for them whose log introduces them (or a richer tally).

