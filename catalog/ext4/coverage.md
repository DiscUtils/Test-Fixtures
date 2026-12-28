# ext4 coverage report

Forms contained in a fixture against forms listed (catalog/ext4/checklist.tsv, made by tools/corpus/common/checklist.py). `tally`: a fixture's image satisfies the form's case rule (catalog/ext4/case-rules.tsv); `proven`: a per-case trigger and proof proved it in a fixture; `claimed`: only a build log introduces it.

**Total: 789 of 793 forms contained (99%).**

## By kind

| | listed | contained | tally | proven | claimed | with a rule | not tallied (`-`) |
|---|---:|---:|---:|---:|---:|---:|---:|
| case | 475 | 474 (100%) | 324 | 0 | 150 | 325 | 150 |
| invariant | 318 | 315 (99%) | 62 | 0 | 253 | 67 | 251 |

## By origin

| | listed | contained | tally | proven | claimed | with a rule | not tallied (`-`) |
|---|---:|---:|---:|---:|---:|---:|---:|
| broken | 318 | 315 (99%) | 62 | 0 | 253 | 67 | 251 |
| field-edit | 82 | 81 (99%) | 29 | 0 | 52 | 30 | 52 |
| foreign | 1 | 1 (100%) | 1 | 0 | 0 | 1 | 0 |
| old | 17 | 17 (100%) | 5 | 0 | 12 | 5 | 12 |
| writer | 375 | 375 (100%) | 289 | 0 | 86 | 289 | 86 |

## By scope

| | listed | contained | tally | proven | claimed | with a rule | not tallied (`-`) |
|---|---:|---:|---:|---:|---:|---:|---:|
| object | 584 | 581 (99%) | 269 | 0 | 312 | 272 | 312 |
| volume | 209 | 208 (100%) | 117 | 0 | 91 | 120 | 89 |

## By area

| | listed | contained | tally | proven | claimed | with a rule | not tallied (`-`) |
|---|---:|---:|---:|---:|---:|---:|---:|
| alloc | 29 | 29 (100%) | 5 | 0 | 24 | 5 | 24 |
| bg | 1 | 1 (100%) | 1 | 0 | 0 | 1 | 0 |
| blockmap | 4 | 4 (100%) | 2 | 0 | 2 | 2 | 2 |
| convert | 8 | 8 (100%) | 4 | 0 | 4 | 4 | 4 |
| crypt | 41 | 41 (100%) | 24 | 0 | 17 | 25 | 16 |
| csum | 24 | 24 (100%) | 18 | 0 | 6 | 18 | 6 |
| dir | 22 | 22 (100%) | 0 | 0 | 22 | 0 | 22 |
| directory | 83 | 83 (100%) | 59 | 0 | 24 | 59 | 24 |
| extents | 24 | 24 (100%) | 6 | 0 | 18 | 6 | 18 |
| fastcommit | 8 | 8 (100%) | 0 | 0 | 8 | 0 | 8 |
| geometry | 1 | 1 (100%) | 0 | 0 | 1 | 0 | 1 |
| htree | 24 | 24 (100%) | 9 | 0 | 15 | 9 | 15 |
| inline | 11 | 11 (100%) | 6 | 0 | 5 | 6 | 5 |
| inode | 50 | 50 (100%) | 45 | 0 | 5 | 45 | 5 |
| inodes | 24 | 24 (100%) | 11 | 0 | 13 | 11 | 13 |
| journal | 145 | 144 (99%) | 43 | 0 | 101 | 44 | 101 |
| layout | 33 | 33 (100%) | 4 | 0 | 29 | 4 | 29 |
| links | 12 | 12 (100%) | 3 | 0 | 9 | 3 | 9 |
| mapping | 46 | 46 (100%) | 38 | 0 | 8 | 38 | 8 |
| mmp | 5 | 5 (100%) | 0 | 0 | 5 | 0 | 5 |
| owner | 2 | 2 (100%) | 1 | 0 | 1 | 1 | 1 |
| quota | 18 | 15 (83%) | 3 | 0 | 12 | 6 | 12 |
| state | 14 | 14 (100%) | 1 | 0 | 13 | 1 | 13 |
| superblock | 70 | 70 (100%) | 51 | 0 | 19 | 52 | 18 |
| verity | 27 | 27 (100%) | 19 | 0 | 8 | 19 | 8 |
| xattr | 67 | 67 (100%) | 33 | 0 | 34 | 33 | 34 |

## Forms per fixture

| fixture | forms |
|---|---:|
| ext4-4k-default | 104 |
| ext4-4k-inv-extents-021 | 98 |
| ext4-4k-inv-extents-003 | 97 |
| ext4-4k-inv-inodes-016 | 97 |
| ext4-4k-inv-inodes-017 | 97 |
| ext4-4k-inv-alloc-002 | 96 |
| ext4-4k-inv-alloc-003 | 96 |
| ext4-4k-inv-alloc-007 | 96 |
| ext4-4k-inv-alloc-008 | 96 |
| ext4-4k-inv-alloc-009 | 96 |
| ext4-4k-inv-alloc-014 | 96 |
| ext4-4k-inv-alloc-016 | 96 |
| ext4-4k-inv-alloc-020 | 96 |
| ext4-4k-inv-alloc-022 | 96 |
| ext4-4k-inv-csum-003 | 96 |
| ext4-4k-inv-extents-001 | 96 |
| ext4-4k-inv-extents-004 | 96 |
| ext4-4k-inv-extents-005 | 96 |
| ext4-4k-inv-extents-006 | 96 |
| ext4-4k-inv-extents-007 | 96 |
| ext4-4k-inv-extents-008 | 96 |
| ext4-4k-inv-extents-010 | 96 |
| ext4-4k-inv-extents-011 | 96 |
| ext4-4k-inv-extents-012 | 96 |
| ext4-4k-inv-extents-013 | 96 |
| ext4-4k-inv-extents-014 | 96 |
| ext4-4k-inv-extents-015 | 96 |
| ext4-4k-inv-extents-016 | 96 |
| ext4-4k-inv-extents-017 | 96 |
| ext4-4k-inv-extents-019 | 96 |
| ext4-4k-inv-extents-020 | 96 |
| ext4-4k-inv-inodes-001 | 96 |
| ext4-4k-inv-inodes-005 | 96 |
| ext4-4k-inv-inodes-006 | 96 |
| ext4-4k-inv-inodes-010 | 96 |
| ext4-4k-inv-inodes-011 | 96 |
| ext4-4k-inv-inodes-012 | 96 |
| ext4-4k-inv-inodes-013 | 96 |
| ext4-4k-inv-inodes-014 | 96 |
| ext4-4k-inv-inodes-015 | 96 |
| ext4-4k-inv-inodes-018 | 96 |
| ext4-4k-inv-inodes-020 | 96 |
| ext4-4k-inv-inodes-024 | 96 |
| ext4-4k-inv-layout-027 | 96 |
| ext4-4k-inv-state-005 | 96 |
| ext4-4k-inv-state-008 | 96 |
| ext4-4k-inv-state-013 | 96 |
| ext4-4k-inv-superblock-004 | 96 |
| ext4-4k-inv-superblock-007 | 96 |
| ext4-4k-inv-superblock-009 | 96 |
| ext4-4k-inv-xattr-001 | 96 |
| ext4-4k-inv-xattr-002 | 96 |
| ext4-4k-inv-xattr-003 | 96 |
| ext4-4k-inv-xattr-004 | 96 |
| ext4-4k-inv-xattr-005 | 96 |
| ext4-4k-inv-xattr-018 | 96 |
| ext4-4k-inv-xattr-019 | 96 |
| ext4-4k-inv-xattr-020 | 96 |
| ext4-4k-inv-xattr-022 | 96 |
| ext4-4k-inv-xattr-023 | 96 |
| ext4-4k-inv-xattr-027 | 96 |
| ext4-4k-inv-extents-018 | 95 |
| ext4-4k-inv-layout-015 | 95 |
| ext4-4k-inv-layout-029 | 95 |
| ext4-4k-inv-xattr-021 | 86 |
| ext4-4k-inv-crypt-001 | 78 |
| ext4-4k-inv-crypt-003 | 78 |
| ext4-4k-inv-crypt-005 | 78 |
| ext4-4k-inv-crypt-008 | 78 |
| ext4-4k-inv-crypt-009 | 78 |
| ext4-4k-inv-crypt-010 | 78 |
| ext4-4k-inv-crypt-011 | 78 |
| ext4-4k-inv-crypt-013 | 78 |
| ext4-4k-encrypt | 77 |
| ext4-4k-encrypt-unlocked | 77 |
| ext4-4k-inv-crypt-002 | 77 |
| ext4-4k-inv-crypt-004 | 77 |
| ext4-4k-inv-crypt-006 | 77 |
| ext4-4k-inv-crypt-007 | 77 |
| ext4-4k-inv-crypt-012 | 74 |
| ext4-4k-casefold-encrypt | 73 |
| ext4-4k-casefold-encrypt-unlocked | 73 |
| ext4-1k-casefold-crypt-rehash | 64 |
| ext4-4k-casefold-crypt-wide | 58 |
| ext4-4k-verity-encrypt | 58 |
| ext4-4k-verity-encrypt-unlocked | 58 |
| ext4-4k-casefold-crypt-wide-unlocked | 57 |
| ext4-4k-edit-xattr | 56 |
| ext4-4k-inv-verity-008 | 55 |
| ext4-4k-verity-1k-max | 55 |
| ext4-4k-edit-inode | 54 |
| ext4-4k-inv-inline-001 | 54 |
| ext4-4k-inv-inline-004 | 54 |
| ext4-4k-inv-verity-002 | 54 |
| ext4-4k-inv-verity-003 | 54 |
| ext4-4k-inv-verity-004 | 54 |
| ext4-4k-inv-verity-005 | 54 |
| ext4-4k-inv-verity-006 | 54 |
| ext4-4k-inv-verity-007 | 54 |
| ext4-4k-inv-inline-005 | 53 |
| ext4-4k-inv-inline-006 | 53 |
| ext4-4k-inv-inline-007 | 53 |
| ext4-4k-inv-inline-008 | 53 |
| ext4-4k-inv-inline-009 | 53 |
| ext4-4k-verity | 53 |
| ext4-1k-journal-dev-dirty-wrap | 52 |
| ext4-4k-encrypt-edit | 52 |
| ext4-4k-encrypt-i128 | 52 |
| ext4-4k-encrypt-i128-unlocked | 52 |
| ext4-4k-inline | 52 |
| ext4-4k-kernel-4-19 | 52 |
| ext4-4k-kernel-5-10-fast-commit-2 | 52 |
| ext4-4k-verity-deep-tree | 52 |
| ext4-1k-tree-shapes | 51 |
| ext4-4k-casefold-htree | 50 |
| ext4-4k-inv-crypt-010-long | 50 |
| ext4-4k-inv-xattr-012 | 50 |
| ext4-4k-inv-htree-020 | 49 |
| ext4-4k-inv-xattr-013 | 49 |
| ext4-4k-inv-xattr-015 | 49 |
| ext4-4k-inv-xattr-026 | 49 |
| ext4-4k-casefold | 48 |
| ext4-4k-ea-inode | 48 |
| ext4-4k-encrypt-contents | 48 |
| ext4-4k-encrypt-contents-unlocked | 48 |
| ext4-4k-encrypt-no-context | 48 |
| ext4-4k-encrypt-several-keys | 48 |
| ext4-4k-encrypt-several-keys-unlocked | 48 |
| ext4-4k-encrypt-stable-inodes | 48 |
| ext4-4k-encrypt-stable-inodes-unlocked | 48 |
| ext4-4k-inv-alloc-015 | 48 |
| ext4-4k-inv-dir-012-enc-slash | 48 |
| ext4-4k-inv-htree-022 | 48 |
| ext4-4k-inv-layout-017 | 48 |
| ext4-4k-inv-xattr-011 | 48 |
| ext4-4k-odd-links-attributes | 48 |
| ext4-1k-kernel-6-12-casefold | 47 |
| ext4-4k-bigalloc | 47 |
| ext4-4k-casefold-htree-ignorable | 47 |
| ext4-4k-encrypt-du-4k | 47 |
| ext4-4k-encrypt-du-4k-unlocked | 47 |
| ext4-4k-inv-blockmap-001 | 47 |
| ext4-4k-inv-blockmap-003 | 47 |
| ext4-4k-inv-blockmap-004 | 47 |
| ext4-4k-inv-dir-012-enc-slash-unlocked | 47 |
| ext4-4k-inv-layout-016 | 47 |
| ext4-4k-inv-links-002 | 47 |
| ext4-4k-inv-links-011 | 47 |
| ext4-4k-kernel-5-10-fast-commit | 47 |
| ext4-4k-bigalloc-symlink-xattr | 46 |
| ext4-4k-blockmap | 46 |
| ext4-4k-casefold-encrypt-edit | 46 |
| ext4-4k-huge | 46 |
| ext4-4k-inv-dir-018 | 46 |
| ext4-4k-inv-dir-019 | 46 |
| ext4-4k-many-inodes | 46 |
| ext4-4k-casefold-encrypt-edit-unlocked | 45 |
| ext4-4k-e2fsprogs-1-43 | 45 |
| ext4-4k-inv-dir-019-unlocked | 45 |
| ext4-4k-inv-journal-021 | 45 |
| ext4-4k-inv-journal-022 | 45 |
| ext4-4k-inv-journal-023 | 45 |
| ext4-4k-journal-dev-48 | 45 |
| ext4-4k-largedir-huge | 45 |
| ext4-4k-state-recovery | 45 |
| ext4-4k-state-recovery-more | 45 |
| ext4-4k-verity-levels-salt | 45 |
| ext4-4k-fast-commit-encrypt-edit | 44 |
| ext4-4k-fast-commit-wrap | 44 |
| ext4-4k-inv-htree-013 | 44 |
| ext4-4k-inv-inline-002 | 44 |
| ext4-4k-inv-journal-020 | 44 |
| ext4-4k-inv-verity-002-no-extents | 44 |
| ext4-4k-journal-dev | 44 |
| ext4-16k-verity-64k-pages | 43 |
| ext4-1k-blocks | 43 |
| ext4-1k-convert-csum | 43 |
| ext4-4k-fast-commit-inode-shapes | 43 |
| ext4-4k-fast-commit-replay | 43 |
| ext4-4k-inv-htree-003 | 43 |
| ext4-4k-inv-htree-004 | 43 |
| ext4-4k-inv-htree-005 | 43 |
| ext4-4k-inv-htree-006 | 43 |
| ext4-4k-inv-htree-007 | 43 |
| ext4-4k-inv-htree-008 | 43 |
| ext4-4k-inv-htree-009 | 43 |
| ext4-4k-inv-htree-010 | 43 |
| ext4-4k-inv-htree-012 | 43 |
| ext4-4k-inv-htree-014 | 43 |
| ext4-4k-inv-htree-015 | 43 |
| ext4-4k-inv-htree-016 | 43 |
| ext4-4k-inv-htree-018 | 43 |
| ext4-4k-inv-htree-023 | 43 |
| ext4-4k-inv-htree-024 | 43 |
| ext4-4k-inv-journal-035 | 43 |
| ext4-4k-inv-verity-003-size | 43 |
| ext4-4k-journal-max | 43 |
| ext4-4k-journal-visible-file-crash | 43 |
| ext4-4k-nojournal-edit | 43 |
| ext4-1k-inv-extents-012-index | 42 |
| ext4-1k-largedir | 42 |
| ext4-4k-ea-odd-entries | 42 |
| ext4-4k-fast-commit-inline-new | 42 |
| ext4-4k-htree-rehash | 42 |
| ext4-4k-huge-no64 | 42 |
| ext4-4k-inv-dir-017 | 42 |
| ext4-4k-inv-htree-019 | 42 |
| ext4-4k-inv-htree-021 | 42 |
| ext4-4k-inv-links-001 | 42 |
| ext4-4k-inv-links-004 | 42 |
| ext4-4k-inv-state-004 | 42 |
| ext4-4k-inv-xattr-024 | 42 |
| ext4-4k-odd-super-values | 42 |
| ext4-4k-verity-desc-max | 42 |
| ext4-4k-verity-signed | 42 |
| ext4-64k-htree | 42 |
| ext4-1k-blockmap-64bit | 41 |
| ext4-1k-blockmap-max | 41 |
| ext4-1k-inv-layout-011 | 41 |
| ext4-4k-fast-commit-casefold-replay | 41 |
| ext4-4k-fast-commit-ranges | 41 |
| ext4-4k-fc-record-details | 41 |
| ext4-4k-inline-no-ext-attr | 41 |
| ext4-4k-inode-high | 41 |
| ext4-4k-inv-extents-004-leaf | 41 |
| ext4-4k-inv-journal-031 | 41 |
| ext4-4k-inv-links-003 | 41 |
| ext4-4k-inv-xattr-010 | 41 |
| ext4-4k-kernel-5-10 | 41 |
| ext4-1k-htree-hash-kinds | 40 |
| ext4-1k-htree-hash-low-bit | 40 |
| ext4-1k-htree-hash-run-nodes | 40 |
| ext4-4k-blockmap-max-size | 40 |
| ext4-4k-ea-inode-edit | 40 |
| ext4-4k-extent-tail-root | 40 |
| ext4-4k-fast-commit-stale-newer | 40 |
| ext4-4k-fast-commit-tune2fs-used | 40 |
| ext4-4k-inline-data-second | 40 |
| ext4-4k-inv-csum-005 | 40 |
| ext4-4k-inv-htree-011 | 40 |
| ext4-4k-inv-inodes-002 | 40 |
| ext4-4k-inv-inodes-009 | 40 |
| ext4-4k-inv-inodes-022 | 40 |
| ext4-4k-inv-journal-034 | 40 |
| ext4-4k-inv-links-007 | 40 |
| ext4-4k-inv-links-010 | 40 |
| ext4-4k-inv-xattr-008 | 40 |
| ext4-4k-inv-xattr-009 | 40 |
| ext4-4k-inv-xattr-016 | 40 |
| ext4-4k-inv-xattr-017 | 40 |
| ext4-4k-journal-content-crash | 40 |
| ext4-4k-journal-debugfs | 40 |
| ext4-4k-journal-edit | 40 |
| ext4-4k-convert-dirindex-off | 39 |
| ext4-4k-ea-inode-i128 | 39 |
| ext4-4k-edit-blockmap | 39 |
| ext4-4k-encrypt-cleared | 39 |
| ext4-4k-fast-commit-tune2fs-crash | 39 |
| ext4-4k-fc-default-area | 39 |
| ext4-4k-hash-seed-zero | 39 |
| ext4-4k-htree-unsigned-names | 39 |
| ext4-4k-huge-fast-commit | 39 |
| ext4-4k-inode128 | 39 |
| ext4-4k-inv-dir-001 | 39 |
| ext4-4k-inv-dir-002 | 39 |
| ext4-4k-inv-dir-003 | 39 |
| ext4-4k-inv-dir-004 | 39 |
| ext4-4k-inv-dir-005 | 39 |
| ext4-4k-inv-dir-006 | 39 |
| ext4-4k-inv-dir-007 | 39 |
| ext4-4k-inv-dir-008 | 39 |
| ext4-4k-inv-dir-009 | 39 |
| ext4-4k-inv-dir-010 | 39 |
| ext4-4k-inv-dir-011 | 39 |
| ext4-4k-inv-dir-012 | 39 |
| ext4-4k-inv-dir-013 | 39 |
| ext4-4k-inv-dir-016 | 39 |
| ext4-4k-inv-dir-020 | 39 |
| ext4-4k-inv-dir-021 | 39 |
| ext4-4k-inv-extents-002 | 39 |
| ext4-4k-inv-htree-002 | 39 |
| ext4-4k-inv-inline-008-rec-len-0 | 39 |
| ext4-4k-inv-inodes-001-past-end | 39 |
| ext4-4k-inv-inodes-017-blockmap | 39 |
| ext4-4k-inv-inodes-019 | 39 |
| ext4-4k-inv-journal-002 | 39 |
| ext4-4k-inv-journal-004 | 39 |
| ext4-4k-inv-journal-005 | 39 |
| ext4-4k-inv-journal-006 | 39 |
| ext4-4k-inv-journal-007 | 39 |
| ext4-4k-inv-journal-008 | 39 |
| ext4-4k-inv-journal-033 | 39 |
| ext4-4k-inv-layout-010 | 39 |
| ext4-4k-inv-layout-012 | 39 |
| ext4-4k-inv-links-005 | 39 |
| ext4-4k-inv-links-006 | 39 |
| ext4-4k-inv-links-008 | 39 |
| ext4-4k-inv-links-009 | 39 |
| ext4-4k-inv-state-014 | 39 |
| ext4-4k-inv-superblock-006 | 39 |
| ext4-4k-inv-superblock-008 | 39 |
| ext4-4k-inv-xattr-005-inline | 39 |
| ext4-4k-journal-readded | 39 |
| ext4-4k-journal-resize-crash | 39 |
| ext4-1k-e2fsprogs-1-45 | 38 |
| ext4-1k-meta-bg-no-sparse | 38 |
| ext4-1k-nojournal-edit-more | 38 |
| ext4-4k-ea-inode-blockmap | 38 |
| ext4-4k-edit-extents | 38 |
| ext4-4k-fast-commit-area-full | 38 |
| ext4-4k-fast-commit-crash-badsecond | 38 |
| ext4-4k-fast-commit-crash-notail | 38 |
| ext4-4k-fast-commit-csum-v2 | 38 |
| ext4-4k-fast-commit-replay-more | 38 |
| ext4-4k-fc-bad-tail-after-good | 38 |
| ext4-4k-fc-blockmap-range | 38 |
| ext4-4k-fc-empty-area | 38 |
| ext4-4k-inv-extents-009 | 38 |
| ext4-4k-inv-extents-010-dir | 38 |
| ext4-4k-inv-fastcommit-001 | 38 |
| ext4-4k-inv-fastcommit-002 | 38 |
| ext4-4k-inv-fastcommit-003 | 38 |
| ext4-4k-inv-fastcommit-003-past-block | 38 |
| ext4-4k-inv-fastcommit-004 | 38 |
| ext4-4k-inv-fastcommit-004-valid-crc | 38 |
| ext4-4k-inv-fastcommit-008 | 38 |
| ext4-4k-inv-inline-004-no-data | 38 |
| ext4-4k-inv-inodes-011-data | 38 |
| ext4-4k-inv-quota-014 | 38 |
| ext4-4k-inv-state-012 | 38 |
| ext4-4k-inv-xattr-025 | 38 |
| ext4-4k-kernel-2-6-28 | 38 |
| ext4-4k-no-csum | 38 |
| ext4-4k-no-huge-file | 38 |
| ext4-4k-quota-project | 38 |
| ext4-4k-verity-edit | 38 |
| ext4-64k-blockmap-triple | 38 |
| ext4-1k-fast-commit-replay | 37 |
| ext4-1k-meta-bg-mixed | 37 |
| ext4-4k-convert-off | 37 |
| ext4-4k-fc-debug-force | 37 |
| ext4-4k-inv-blockmap-001-indirect | 37 |
| ext4-4k-inv-csum-001 | 37 |
| ext4-4k-inv-extents-010-end | 37 |
| ext4-4k-inv-inodes-021 | 37 |
| ext4-4k-inv-layout-019 | 37 |
| ext4-4k-inv-quota-003 | 37 |
| ext4-4k-inv-quota-004 | 37 |
| ext4-4k-inv-quota-005 | 37 |
| ext4-4k-inv-quota-006 | 37 |
| ext4-4k-inv-quota-007 | 37 |
| ext4-4k-inv-quota-008 | 37 |
| ext4-4k-inv-quota-009 | 37 |
| ext4-4k-inv-quota-010 | 37 |
| ext4-4k-inv-quota-012 | 37 |
| ext4-4k-inv-quota-013 | 37 |
| ext4-4k-inv-quota-016 | 37 |
| ext4-4k-inv-state-007 | 37 |
| ext4-4k-inv-state-009 | 37 |
| ext4-4k-journal-tid-wrap | 37 |
| ext4-4k-no-64bit-edit | 37 |
| ext4-4k-size-high-no-large-file | 37 |
| ext4-4k-symlink-absolute | 37 |
| ext4-4k-unwritten-old-bytes | 37 |
| ext4-64k-blocks | 37 |
| ext4-1k-desc1024 | 36 |
| ext4-1k-dir-no-tail | 36 |
| ext4-1k-inv-htree-017 | 36 |
| ext4-1k-meta-bg-sparse-super2 | 36 |
| ext4-4k-desc128 | 36 |
| ext4-4k-edit-htree | 36 |
| ext4-4k-edit-sb | 36 |
| ext4-4k-fast-commit-i128-replay | 36 |
| ext4-4k-hurd | 36 |
| ext4-4k-imagic | 36 |
| ext4-4k-inv-journal-009-both | 36 |
| ext4-4k-inv-journal-028 | 36 |
| ext4-4k-inv-journal-032 | 36 |
| ext4-4k-inv-layout-012-cut | 36 |
| ext4-4k-inv-layout-021 | 36 |
| ext4-4k-inv-layout-022 | 36 |
| ext4-4k-inv-links-012-size-100 | 36 |
| ext4-4k-inv-quota-001 | 36 |
| ext4-4k-inv-superblock-011 | 36 |
| ext4-4k-inv-xattr-005-wrap | 36 |
| ext4-4k-inv-xattr-007 | 36 |
| ext4-4k-journal-async-crash | 36 |
| ext4-4k-journal-debugfs-more | 36 |
| ext4-4k-journal-stale-descriptor | 36 |
| ext4-4k-journal-v2-tags-32bit | 36 |
| ext4-4k-max-file | 36 |
| ext4-4k-max-ipg | 36 |
| ext4-4k-mmp-fsck | 36 |
| ext4-4k-no-64bit | 36 |
| ext4-4k-no-huge-file-max | 36 |
| ext4-4k-orphan-live-truncate | 36 |
| ext4-4k-quota | 36 |
| ext4-4k-recovery-stale-blocks | 36 |
| ext4-4k-recovery-stale-tx | 36 |
| ext4-4k-recovery-uuid-mismatch | 36 |
| ext4-4k-state-orphan-file | 36 |
| ext4-4k-volume-short | 36 |
| ext4-4k-want-extra-isize-120 | 36 |
| ext4-64k-inline-big-inode | 36 |
| ext4-1k-bigalloc | 35 |
| ext4-1k-desc-size-128 | 35 |
| ext4-4k-bigalloc-c1 | 35 |
| ext4-4k-convert-csum-int | 35 |
| ext4-4k-csum-seed-off | 35 |
| ext4-4k-ea-inode-big-value | 35 |
| ext4-4k-inode4096 | 35 |
| ext4-4k-inv-alloc-011 | 35 |
| ext4-4k-inv-journal-003 | 35 |
| ext4-4k-inv-journal-009 | 35 |
| ext4-4k-inv-journal-026 | 35 |
| ext4-4k-inv-journal-027 | 35 |
| ext4-4k-inv-journal-029 | 35 |
| ext4-4k-inv-journal-030 | 35 |
| ext4-4k-inv-mmp-005 | 35 |
| ext4-4k-inv-xattr-022-acl-tag | 35 |
| ext4-4k-journal-data-recovery | 35 |
| ext4-4k-kernel-3-16 | 35 |
| ext4-4k-no-csum-edit-htree | 35 |
| ext4-4k-odd-extra-isize-reserved | 35 |
| ext4-4k-project | 35 |
| ext4-4k-recovery-torn-commit | 35 |
| ext4-1k-journal-revoke-visible | 34 |
| ext4-4k-bigalloc-c256m | 34 |
| ext4-4k-boot-code | 34 |
| ext4-4k-casefold-nofallback | 34 |
| ext4-4k-convert-features-off | 34 |
| ext4-4k-edit-iblocks-high | 34 |
| ext4-4k-inv-alloc-004 | 34 |
| ext4-4k-inv-alloc-007-live-file | 34 |
| ext4-4k-inv-dir-014 | 34 |
| ext4-4k-inv-dir-015 | 34 |
| ext4-4k-inv-extents-016-folder | 34 |
| ext4-4k-inv-fastcommit-005 | 34 |
| ext4-4k-inv-fastcommit-006 | 34 |
| ext4-4k-inv-fastcommit-007 | 34 |
| ext4-4k-inv-htree-023-linear | 34 |
| ext4-4k-inv-inodes-003-size | 34 |
| ext4-4k-inv-inodes-018-huge-dir | 34 |
| ext4-4k-inv-journal-010 | 34 |
| ext4-4k-inv-journal-011 | 34 |
| ext4-4k-inv-journal-012 | 34 |
| ext4-4k-inv-journal-015 | 34 |
| ext4-4k-inv-journal-019 | 34 |
| ext4-4k-inv-mmp-001 | 34 |
| ext4-4k-inv-mmp-002 | 34 |
| ext4-4k-inv-mmp-003 | 34 |
| ext4-4k-inv-mmp-004 | 34 |
| ext4-4k-inv-xattr-005-in-list | 34 |
| ext4-4k-journal-v2-dirty | 34 |
| ext4-4k-links-wrapped | 34 |
| ext4-4k-mmp | 34 |
| ext4-4k-no-csum-seed | 34 |
| ext4-4k-no-dir-index | 34 |
| ext4-4k-no-extra-isize | 34 |
| ext4-4k-recovery-bad-first | 34 |
| ext4-4k-sb-limits | 34 |
| ext4-4k-sb-names-utf8 | 34 |
| ext4-4k-shared-blocks | 34 |
| ext4-4k-state-errors | 34 |
| ext4-4k-state-needs-recovery-empty | 34 |
| ext4-4k-state-recovery-one | 34 |
| ext4-4k-uuid-change | 34 |
| ext4-1k-i128-minipg | 33 |
| ext4-1k-meta-bg-equal | 33 |
| ext4-4k-dir-blocks-past-size | 33 |
| ext4-4k-inv-alloc-005 | 33 |
| ext4-4k-inv-inline-003 | 33 |
| ext4-4k-inv-inodes-023 | 33 |
| ext4-4k-inv-journal-013-dirty | 33 |
| ext4-4k-inv-state-003 | 33 |
| ext4-4k-journal-debugfs-no-commit | 33 |
| ext4-4k-journal-removed-recover | 33 |
| ext4-4k-journal-revoke-counts | 33 |
| ext4-4k-journal-uncommitted-visible | 33 |
| ext4-4k-journal-wrap-revoke | 33 |
| ext4-4k-no-filetype | 33 |
| ext4-4k-nojournal-crash | 33 |
| ext4-4k-desc-size-32bit-groups | 32 |
| ext4-4k-ea-inode-no-csum | 32 |
| ext4-4k-edit-fc-crc | 32 |
| ext4-4k-edit-fc-midblock | 32 |
| ext4-4k-edit-fc-rereplay | 32 |
| ext4-4k-ext3 | 32 |
| ext4-4k-fast-commit-replay-2 | 32 |
| ext4-4k-inv-journal-013 | 32 |
| ext4-4k-inv-journal-024 | 32 |
| ext4-4k-inv-owner-001 | 32 |
| ext4-4k-inv-state-010 | 32 |
| ext4-4k-inv-xattr-006 | 32 |
| ext4-4k-journal-errno-dirty | 32 |
| ext4-4k-meta-bg-resize | 32 |
| ext4-4k-no-csum-jcsum-v1 | 32 |
| ext4-4k-os-freebsd | 32 |
| ext4-4k-project-i128 | 32 |
| ext4-1k-stale-inode-table | 31 |
| ext4-4k-csum-off | 31 |
| ext4-4k-e2fsprogs-1-42 | 31 |
| ext4-4k-edit-fc-tags | 31 |
| ext4-4k-hurd-i256 | 31 |
| ext4-4k-inv-alloc-010 | 31 |
| ext4-4k-inv-alloc-012 | 31 |
| ext4-4k-inv-alloc-013 | 31 |
| ext4-4k-inv-alloc-017 | 31 |
| ext4-4k-inv-alloc-021 | 31 |
| ext4-4k-inv-convert-001 | 31 |
| ext4-4k-inv-inodes-007 | 31 |
| ext4-4k-inv-inodes-008 | 31 |
| ext4-4k-inv-journal-004-fc-blocks | 31 |
| ext4-4k-inv-journal-014 | 31 |
| ext4-4k-inv-journal-032-no-checksum | 31 |
| ext4-4k-inv-journal-036 | 31 |
| ext4-4k-inv-layout-018 | 31 |
| ext4-4k-inv-layout-020 | 31 |
| ext4-4k-inv-layout-023 | 31 |
| ext4-4k-inv-layout-030 | 31 |
| ext4-4k-inv-links-012 | 31 |
| ext4-4k-inv-state-001 | 31 |
| ext4-4k-inv-state-002 | 31 |
| ext4-4k-inv-state-006 | 31 |
| ext4-4k-inv-state-011 | 31 |
| ext4-4k-inv-superblock-010 | 31 |
| ext4-4k-journal-v1-32bit | 31 |
| ext4-4k-nojournal | 31 |
| ext4-4k-state-errors-orphan-list | 31 |
| ext4-1k-extent-max | 30 |
| ext4-1k-inv-layout-025 | 30 |
| ext4-4k-convert | 30 |
| ext4-4k-edit-bg | 30 |
| ext4-4k-groups | 30 |
| ext4-4k-groups-backup-mount | 30 |
| ext4-4k-groups-badblocks | 30 |
| ext4-4k-inv-alloc-010-inode-tables | 30 |
| ext4-4k-jcsum-v1-crash | 30 |
| ext4-4k-journal-checksum-v1 | 30 |
| ext4-4k-meta-bg | 30 |
| ext4-1k-bigalloc-meta-bg | 29 |
| ext4-4k-csum-seed-no-csum | 29 |
| ext4-4k-edit-dir | 29 |
| ext4-4k-extent-max-unwritten | 29 |
| ext4-4k-hurd-no-filetype | 29 |
| ext4-4k-inv-alloc-019-flags | 29 |
| ext4-4k-inv-dir-001-name-len | 29 |
| ext4-4k-inv-dir-004-journal-inode | 29 |
| ext4-4k-inv-dir-012-nul | 29 |
| ext4-4k-inv-dir-013-type-32 | 29 |
| ext4-4k-journal-no64 | 29 |
| ext4-4k-sb-names | 29 |
| ext4-4k-sparse-super-groups | 29 |
| ext4-64k-no-csum | 29 |
| ext4-4k-uninit-bg-no64 | 28 |
| ext4-64k-e2fsprogs-1-41 | 27 |
| ext4-4k-rev0-extent-filetype | 25 |
| ext4-4k-inv-layout-024 | 23 |
| ext4-4k-uninit-bg | 22 |
| ext4-4k-inv-alloc-018 | 20 |
| ext4-4k-rev0-zero-inode-size | 20 |
| ext4-4k-rev0 | 19 |
| ext4-4k-rev0-features | 19 |
| ext4-4k-edit-bpg8 | 18 |
| ext4-4k-inv-alloc-001 | 14 |
| ext4-4k-inv-alloc-006 | 14 |
| ext4-4k-inv-csum-002 | 14 |
| ext4-4k-inv-csum-004 | 14 |
| ext4-4k-inv-journal-016-range | 14 |
| ext4-64k-inv-layout-032 | 14 |
| ext4-4k-inv-journal-001 | 13 |
| ext4-4k-inv-layout-001 | 13 |
| ext4-4k-inv-journal-018 | 12 |
| ext4-1k-inv-layout-004 | 7 |
| ext4-4k-inv-layout-002 | 7 |
| ext4-4k-inv-layout-003 | 7 |
| ext4-4k-inv-layout-004-bigalloc | 7 |
| ext4-4k-inv-layout-005 | 7 |
| ext4-4k-inv-layout-006 | 7 |
| ext4-4k-inv-layout-006-desc-32 | 7 |
| ext4-4k-inv-layout-007 | 7 |
| ext4-4k-inv-layout-008 | 7 |
| ext4-4k-inv-layout-009 | 7 |
| ext4-4k-inv-layout-013 | 7 |
| ext4-4k-inv-layout-014 | 7 |
| ext4-4k-inv-layout-026 | 7 |
| ext4-4k-inv-layout-031 | 7 |
| ext4-4k-inv-layout-033 | 7 |
| ext4-4k-inv-superblock-002 | 7 |
| ext4-4k-inv-superblock-003 | 7 |
| ext4-4k-inv-superblock-005 | 7 |
| ext4-4k-inv-superblock-001 | 6 |
| ext4-4k-inv-superblock-001-old-copies | 6 |

## Uncovered forms with a case rule (the next gap fixtures)

Writer-produced first; each line: id, origin, scope, rule, form.

- EXT4-JOURNAL-108 (field-edit, volume) `ext4:sb.block_count>4294967296 & ext4:journal.descriptors>0 & ext4:sb.feature.needs_recovery & !ext4:sb.feature.fast_commit`: Dirty ordinary log whose tags name blocks above 2^32 (t_blocknr_high non-zero)
- EXT4-INV-QUOTA-002 (broken, object) `ext4:sb.feature.quota & ext4:inode.number=3 & !ext4:inode.type=file | ext4:sb.feature.quota & ext4:inode.number=4 & !ext4:inode.type=file`: A quota inode named in the superblock is a regular file (the all-zero inode left by an interrupted tune2fs -O ^quota is the removed case "Superblock names a ...
- EXT4-INV-QUOTA-011 (broken, object) `ext4:sb.feature.quota & ext4:inode.number=3 & ext4:inode.size<32 | ext4:sb.feature.quota & ext4:inode.number=4 & ext4:inode.size<32`: A quota file named in the superblock is at least 32 bytes long: the 8-byte header plus the 24-byte info block.
- EXT4-INV-QUOTA-015 (broken, object) `!ext4:sb.feature.quota & ext4:inode.number=3 & ext4:inode.links>0 | !ext4:sb.feature.quota & ext4:inode.number=4 & ext4:inode.links>0`: With the quota feature clear, the inode named by s_usr_quota_inum (the reserved inode 3), s_grp_quota_inum (4) or s_prj_quota_inum (the project quota inode) ...

## Uncovered forms without a case rule (0)

These need a fixture built for them whose log introduces them (or a richer tally).

