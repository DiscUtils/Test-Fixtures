# ext4 coverage report

Forms contained in a fixture against forms listed (catalog/ext4/checklist.tsv, made by tools/corpus/common/checklist.py). `tally`: a fixture's image satisfies the form's case rule (catalog/ext4/case-rules.tsv); `proven`: a per-case trigger and proof proved it in a fixture; `claimed`: only a build log introduces it.

**Total: 1259 of 1259 forms contained (100%).**

## By kind

| | listed | contained | tally | proven | claimed | with a rule | not tallied (`-`) |
|---|---:|---:|---:|---:|---:|---:|---:|
| case | 945 | 945 (100%) | 659 | 0 | 286 | 659 | 286 |
| invariant | 314 | 314 (100%) | 65 | 0 | 249 | 67 | 247 |

## By origin

| | listed | contained | tally | proven | claimed | with a rule | not tallied (`-`) |
|---|---:|---:|---:|---:|---:|---:|---:|
| broken | 314 | 314 (100%) | 65 | 0 | 249 | 67 | 247 |
| field-edit | 147 | 147 (100%) | 63 | 0 | 84 | 63 | 84 |
| foreign | 2 | 2 (100%) | 1 | 0 | 1 | 1 | 1 |
| old | 49 | 49 (100%) | 22 | 0 | 27 | 22 | 27 |
| writer | 747 | 747 (100%) | 573 | 0 | 174 | 573 | 174 |

## By scope

| | listed | contained | tally | proven | claimed | with a rule | not tallied (`-`) |
|---|---:|---:|---:|---:|---:|---:|---:|
| object | 817 | 817 (100%) | 416 | 0 | 401 | 416 | 401 |
| volume | 442 | 442 (100%) | 308 | 0 | 134 | 310 | 132 |

## By area

| | listed | contained | tally | proven | claimed | with a rule | not tallied (`-`) |
|---|---:|---:|---:|---:|---:|---:|---:|
| alloc | 60 | 60 (100%) | 28 | 0 | 32 | 28 | 32 |
| blockmap | 4 | 4 (100%) | 2 | 0 | 2 | 2 | 2 |
| convert | 18 | 18 (100%) | 10 | 0 | 8 | 10 | 8 |
| crypt | 54 | 54 (100%) | 39 | 0 | 15 | 40 | 14 |
| csum | 32 | 32 (100%) | 25 | 0 | 7 | 25 | 7 |
| dir | 21 | 21 (100%) | 0 | 0 | 21 | 0 | 21 |
| directory | 107 | 107 (100%) | 77 | 0 | 30 | 77 | 30 |
| extents | 23 | 23 (100%) | 6 | 0 | 17 | 6 | 17 |
| fastcommit | 8 | 8 (100%) | 0 | 0 | 8 | 0 | 8 |
| htree | 24 | 24 (100%) | 9 | 0 | 15 | 9 | 15 |
| inline | 9 | 9 (100%) | 5 | 0 | 4 | 5 | 4 |
| inode | 101 | 101 (100%) | 77 | 0 | 24 | 77 | 24 |
| inodes | 24 | 24 (100%) | 11 | 0 | 13 | 11 | 13 |
| journal | 235 | 235 (100%) | 101 | 0 | 134 | 101 | 134 |
| layout | 32 | 32 (100%) | 4 | 0 | 28 | 4 | 28 |
| links | 11 | 11 (100%) | 3 | 0 | 8 | 3 | 8 |
| mapping | 84 | 84 (100%) | 65 | 0 | 19 | 65 | 19 |
| mmp | 5 | 5 (100%) | 0 | 0 | 5 | 0 | 5 |
| owner | 1 | 1 (100%) | 0 | 0 | 1 | 0 | 1 |
| quota | 59 | 59 (100%) | 27 | 0 | 32 | 27 | 32 |
| state | 14 | 14 (100%) | 1 | 0 | 13 | 1 | 13 |
| superblock | 203 | 203 (100%) | 153 | 0 | 50 | 154 | 49 |
| verity | 35 | 35 (100%) | 28 | 0 | 7 | 28 | 7 |
| xattr | 95 | 95 (100%) | 53 | 0 | 42 | 53 | 42 |

## Forms per fixture

| fixture | forms |
|---|---:|
| ext4-4k-default | 216 |
| ext4-4k-inv-alloc-008 | 190 |
| ext4-4k-inv-extents-021 | 189 |
| ext4-4k-inv-extents-003 | 188 |
| ext4-4k-inv-inodes-001 | 188 |
| ext4-4k-inv-inodes-005 | 188 |
| ext4-4k-inv-inodes-016 | 188 |
| ext4-4k-inv-inodes-017 | 188 |
| ext4-4k-inv-alloc-002 | 187 |
| ext4-4k-inv-alloc-003 | 187 |
| ext4-4k-inv-alloc-009 | 187 |
| ext4-4k-inv-alloc-020 | 187 |
| ext4-4k-inv-alloc-022 | 187 |
| ext4-4k-inv-csum-001 | 187 |
| ext4-4k-inv-csum-003 | 187 |
| ext4-4k-inv-extents-001 | 187 |
| ext4-4k-inv-extents-004 | 187 |
| ext4-4k-inv-extents-005 | 187 |
| ext4-4k-inv-extents-006 | 187 |
| ext4-4k-inv-extents-007 | 187 |
| ext4-4k-inv-extents-008 | 187 |
| ext4-4k-inv-extents-010 | 187 |
| ext4-4k-inv-extents-011 | 187 |
| ext4-4k-inv-extents-012 | 187 |
| ext4-4k-inv-extents-013 | 187 |
| ext4-4k-inv-extents-014 | 187 |
| ext4-4k-inv-extents-015 | 187 |
| ext4-4k-inv-extents-016 | 187 |
| ext4-4k-inv-extents-017 | 187 |
| ext4-4k-inv-extents-019 | 187 |
| ext4-4k-inv-extents-020 | 187 |
| ext4-4k-inv-inodes-002 | 187 |
| ext4-4k-inv-inodes-006 | 187 |
| ext4-4k-inv-inodes-010 | 187 |
| ext4-4k-inv-inodes-011 | 187 |
| ext4-4k-inv-inodes-012 | 187 |
| ext4-4k-inv-inodes-013 | 187 |
| ext4-4k-inv-inodes-014 | 187 |
| ext4-4k-inv-inodes-015 | 187 |
| ext4-4k-inv-inodes-018 | 187 |
| ext4-4k-inv-inodes-020 | 187 |
| ext4-4k-inv-inodes-024 | 187 |
| ext4-4k-inv-layout-010 | 187 |
| ext4-4k-inv-layout-012 | 187 |
| ext4-4k-inv-layout-027 | 187 |
| ext4-4k-inv-state-005 | 187 |
| ext4-4k-inv-state-007 | 187 |
| ext4-4k-inv-state-008 | 187 |
| ext4-4k-inv-state-009 | 187 |
| ext4-4k-inv-state-013 | 187 |
| ext4-4k-inv-state-014 | 187 |
| ext4-4k-inv-superblock-004 | 187 |
| ext4-4k-inv-superblock-006 | 187 |
| ext4-4k-inv-superblock-007 | 187 |
| ext4-4k-inv-superblock-009 | 187 |
| ext4-4k-inv-xattr-001 | 187 |
| ext4-4k-inv-xattr-002 | 187 |
| ext4-4k-inv-xattr-003 | 187 |
| ext4-4k-inv-xattr-004 | 187 |
| ext4-4k-inv-xattr-005 | 187 |
| ext4-4k-inv-xattr-006 | 187 |
| ext4-4k-inv-xattr-018 | 187 |
| ext4-4k-inv-xattr-019 | 187 |
| ext4-4k-inv-xattr-020 | 187 |
| ext4-4k-inv-xattr-022 | 187 |
| ext4-4k-inv-xattr-023 | 187 |
| ext4-4k-inv-xattr-027 | 187 |
| ext4-4k-inv-alloc-014 | 186 |
| ext4-4k-inv-alloc-016 | 186 |
| ext4-4k-inv-layout-029 | 186 |
| ext4-4k-inv-alloc-007 | 185 |
| ext4-4k-inv-extents-018 | 183 |
| ext4-4k-inv-layout-015 | 183 |
| ext4-4k-inv-superblock-011 | 183 |
| ext4-4k-inv-xattr-021 | 172 |
| ext4-4k-inv-crypt-001 | 162 |
| ext4-4k-inv-crypt-003 | 162 |
| ext4-4k-inv-crypt-005 | 162 |
| ext4-4k-inv-crypt-008 | 162 |
| ext4-4k-inv-crypt-009 | 162 |
| ext4-4k-inv-crypt-010 | 162 |
| ext4-4k-inv-crypt-011 | 162 |
| ext4-4k-inv-crypt-013 | 162 |
| ext4-4k-encrypt | 161 |
| ext4-4k-encrypt-unlocked | 161 |
| ext4-4k-inv-crypt-002 | 161 |
| ext4-4k-inv-crypt-004 | 161 |
| ext4-4k-inv-crypt-006 | 161 |
| ext4-4k-inv-crypt-007 | 161 |
| ext4-4k-inv-crypt-012 | 147 |
| ext4-4k-casefold-encrypt | 146 |
| ext4-4k-casefold-encrypt-unlocked | 146 |
| ext4-4k-verity-4k-max | 136 |
| ext4-4k-verity-1k-max | 134 |
| ext4-4k-verity-encrypt | 131 |
| ext4-4k-verity-encrypt-unlocked | 131 |
| ext4-4k-inv-alloc-015 | 130 |
| ext4-4k-inv-layout-017 | 130 |
| ext4-4k-verity-deep-tree | 130 |
| ext4-4k-bigalloc | 129 |
| ext4-4k-edit-xattr | 129 |
| ext4-4k-inv-inline-001 | 128 |
| ext4-4k-inv-inline-004 | 128 |
| ext4-4k-inv-verity-008 | 128 |
| ext4-4k-inv-inline-005 | 127 |
| ext4-4k-inv-inline-006 | 127 |
| ext4-4k-inv-inline-007 | 127 |
| ext4-4k-inv-inline-008 | 127 |
| ext4-4k-inv-inline-009 | 127 |
| ext4-4k-inv-verity-002 | 127 |
| ext4-4k-inv-verity-003 | 127 |
| ext4-4k-inv-verity-004 | 127 |
| ext4-4k-inv-verity-005 | 127 |
| ext4-4k-inv-verity-006 | 127 |
| ext4-4k-inv-verity-007 | 127 |
| ext4-4k-edit-inode | 126 |
| ext4-4k-inline | 126 |
| ext4-4k-inv-layout-016 | 126 |
| ext4-4k-verity | 126 |
| ext4-4k-kernel-5-10-fast-commit-2 | 125 |
| ext4-4k-encrypt-edit | 124 |
| ext4-4k-bigalloc-quota | 122 |
| ext4-4k-kernel-4-19 | 122 |
| ext4-4k-fast-commit-replay | 121 |
| ext4-4k-inv-xattr-012 | 121 |
| ext4-4k-inv-xattr-025 | 121 |
| ext4-4k-inv-xattr-026 | 121 |
| ext4-4k-inv-xattr-013 | 120 |
| ext4-4k-inv-xattr-015 | 120 |
| ext4-4k-ea-inode | 119 |
| ext4-4k-encrypt-i128 | 119 |
| ext4-4k-encrypt-i128-unlocked | 119 |
| ext4-4k-huge | 119 |
| ext4-4k-inv-xattr-011 | 119 |
| ext4-4k-kernel-3-6 | 119 |
| ext4-4k-journal-dev-huge | 118 |
| ext4-4k-largedir-huge | 118 |
| ext4-4k-inv-htree-020 | 117 |
| ext4-4k-journal-max | 117 |
| ext4-4k-kernel-5-10-fast-commit | 117 |
| ext4-4k-casefold | 116 |
| ext4-4k-inv-htree-022 | 116 |
| ext4-4k-many-inodes | 116 |
| ext4-4k-edit-migrate | 115 |
| ext4-4k-encrypt-stable-inodes | 115 |
| ext4-4k-encrypt-stable-inodes-unlocked | 115 |
| ext4-4k-inline-encrypt | 115 |
| ext4-4k-inode-high | 115 |
| ext4-1k-fast-commit-replay | 114 |
| ext4-4k-inv-state-012 | 113 |
| ext4-4k-journal-2g | 113 |
| ext4-4k-journal-dev-fast-commit | 113 |
| ext4-1k-kernel-6-12-casefold | 112 |
| ext4-4k-bigalloc-mmp | 112 |
| ext4-4k-casefold-encrypt-edit | 112 |
| ext4-4k-e2fsprogs-1-43 | 112 |
| ext4-4k-fast-commit-wrap | 112 |
| ext4-4k-inv-dir-018 | 112 |
| ext4-4k-inv-dir-019 | 112 |
| ext4-4k-inv-journal-021 | 112 |
| ext4-4k-inv-journal-022 | 112 |
| ext4-4k-inv-journal-023 | 112 |
| ext4-4k-journal-dev | 112 |
| ext4-4k-many-inodes-no-dir-nlink | 112 |
| ext4-4k-state-orphan-file-full | 112 |
| ext4-1k-blocks | 111 |
| ext4-4k-casefold-encrypt-edit-unlocked | 111 |
| ext4-4k-fast-commit-encrypt-edit | 111 |
| ext4-4k-fast-commit-inline-replay | 111 |
| ext4-4k-huge-fast-commit | 111 |
| ext4-4k-huge-no64 | 111 |
| ext4-4k-inv-htree-013 | 111 |
| ext4-4k-inv-htree-017 | 111 |
| ext4-4k-journal-dev-48 | 111 |
| ext4-4k-journal-dev-49 | 111 |
| ext4-4k-journal-dev-shared | 111 |
| ext4-4k-state-recovery | 111 |
| ext4-1k-largedir | 110 |
| ext4-4k-inv-htree-003 | 110 |
| ext4-4k-inv-htree-006 | 110 |
| ext4-4k-inv-htree-007 | 110 |
| ext4-4k-inv-htree-008 | 110 |
| ext4-4k-inv-htree-009 | 110 |
| ext4-4k-inv-htree-010 | 110 |
| ext4-4k-inv-htree-012 | 110 |
| ext4-4k-inv-htree-014 | 110 |
| ext4-4k-inv-htree-015 | 110 |
| ext4-4k-inv-htree-016 | 110 |
| ext4-4k-inv-htree-018 | 110 |
| ext4-4k-inv-htree-023 | 110 |
| ext4-4k-inv-htree-024 | 110 |
| ext4-4k-inv-journal-035 | 110 |
| ext4-4k-quota-project | 110 |
| ext4-16k-verity-64k-pages | 109 |
| ext4-1k-journal-dev | 109 |
| ext4-1k-quota-tail-block | 109 |
| ext4-4k-bigalloc-noflex | 109 |
| ext4-4k-htree-rehash | 109 |
| ext4-4k-inv-htree-004 | 109 |
| ext4-4k-inv-htree-005 | 109 |
| ext4-4k-inv-htree-019 | 109 |
| ext4-4k-inv-inline-002 | 109 |
| ext4-4k-inv-journal-020 | 109 |
| ext4-4k-kernel-3-1 | 109 |
| ext4-4k-orphan-file-crash-more | 109 |
| ext4-4k-quota | 109 |
| ext4-4k-state-orphan-file | 109 |
| ext4-1k-e2fsprogs-1-47-3 | 108 |
| ext4-1k-inv-layout-011 | 108 |
| ext4-4k-edit-extents | 108 |
| ext4-4k-fast-commit-casefold-replay | 108 |
| ext4-4k-inv-alloc-011 | 108 |
| ext4-4k-inv-htree-021 | 108 |
| ext4-4k-inv-links-004 | 108 |
| ext4-4k-journal-debugfs | 108 |
| ext4-4k-sparse-super2 | 108 |
| ext4-64k-htree | 108 |
| ext4-1k-blockmap-journal-tind | 107 |
| ext4-1k-flex16-full-groups | 107 |
| ext4-4k-bigalloc-c1 | 107 |
| ext4-4k-ea-inode-quota | 107 |
| ext4-4k-inline-casefold | 107 |
| ext4-4k-inv-dir-017 | 107 |
| ext4-4k-inv-journal-031 | 107 |
| ext4-4k-inv-journal-034 | 107 |
| ext4-4k-inv-links-001 | 107 |
| ext4-4k-inv-links-005 | 107 |
| ext4-4k-inv-xattr-024 | 107 |
| ext4-4k-journal-dev-fresh | 107 |
| ext4-4k-kernel-5-10 | 107 |
| ext4-4k-quota-lists | 107 |
| ext4-4k-quota-visible | 107 |
| ext4-4k-ea-inode-edit | 106 |
| ext4-4k-edit-blockmap | 106 |
| ext4-4k-fast-commit-replay-more | 106 |
| ext4-4k-inv-links-003 | 106 |
| ext4-4k-inv-xattr-010 | 106 |
| ext4-4k-journal-edit | 106 |
| ext4-4k-kernel-2-6-28 | 106 |
| ext4-4k-orphan-file-size-16m | 106 |
| ext4-4k-resize-online | 106 |
| ext4-4k-state-recovery-more | 106 |
| ext4-4k-bigalloc-c32 | 105 |
| ext4-4k-bigalloc-no64 | 105 |
| ext4-4k-ea-inode-orphan-list | 105 |
| ext4-4k-groups | 105 |
| ext4-4k-inode128 | 105 |
| ext4-4k-inv-dir-002 | 105 |
| ext4-4k-inv-dir-004 | 105 |
| ext4-4k-inv-dir-006 | 105 |
| ext4-4k-inv-dir-010 | 105 |
| ext4-4k-inv-dir-012 | 105 |
| ext4-4k-inv-dir-013 | 105 |
| ext4-4k-inv-htree-002 | 105 |
| ext4-4k-inv-inodes-009 | 105 |
| ext4-4k-inv-inodes-022 | 105 |
| ext4-4k-inv-links-007 | 105 |
| ext4-4k-inv-links-010 | 105 |
| ext4-4k-inv-quota-014 | 105 |
| ext4-4k-inv-xattr-008 | 105 |
| ext4-4k-inv-xattr-009 | 105 |
| ext4-4k-inv-xattr-016 | 105 |
| ext4-4k-inv-xattr-017 | 105 |
| ext4-4k-nojournal-edit | 105 |
| ext4-4k-resize-none | 105 |
| ext4-4k-state-errors-fuse2fs | 105 |
| ext4-1k-bigalloc | 104 |
| ext4-1k-i128-minipg | 104 |
| ext4-4k-inv-blockmap-001 | 104 |
| ext4-4k-inv-blockmap-003 | 104 |
| ext4-4k-inv-blockmap-004 | 104 |
| ext4-4k-inv-csum-005 | 104 |
| ext4-4k-inv-dir-001 | 104 |
| ext4-4k-inv-dir-003 | 104 |
| ext4-4k-inv-dir-005 | 104 |
| ext4-4k-inv-dir-007 | 104 |
| ext4-4k-inv-dir-008 | 104 |
| ext4-4k-inv-dir-009 | 104 |
| ext4-4k-inv-dir-011 | 104 |
| ext4-4k-inv-dir-016 | 104 |
| ext4-4k-inv-dir-020 | 104 |
| ext4-4k-inv-dir-021 | 104 |
| ext4-4k-inv-extents-002 | 104 |
| ext4-4k-inv-journal-002 | 104 |
| ext4-4k-inv-journal-006 | 104 |
| ext4-4k-inv-journal-007 | 104 |
| ext4-4k-inv-journal-008 | 104 |
| ext4-4k-inv-journal-033 | 104 |
| ext4-4k-inv-links-002 | 104 |
| ext4-4k-inv-links-006 | 104 |
| ext4-4k-inv-links-008 | 104 |
| ext4-4k-inv-links-009 | 104 |
| ext4-4k-inv-links-011 | 104 |
| ext4-4k-inv-quota-003 | 104 |
| ext4-4k-inv-quota-004 | 104 |
| ext4-4k-inv-quota-005 | 104 |
| ext4-4k-inv-quota-006 | 104 |
| ext4-4k-inv-quota-007 | 104 |
| ext4-4k-inv-quota-008 | 104 |
| ext4-4k-inv-quota-009 | 104 |
| ext4-4k-inv-quota-010 | 104 |
| ext4-4k-inv-quota-012 | 104 |
| ext4-4k-inv-quota-013 | 104 |
| ext4-4k-inv-quota-016 | 104 |
| ext4-4k-inv-superblock-008 | 104 |
| ext4-4k-state-errors-orphans | 104 |
| ext4-4k-blockmap | 103 |
| ext4-4k-ea-inode-crash | 103 |
| ext4-4k-ea-inode-i128 | 103 |
| ext4-4k-fast-commit-area-full | 103 |
| ext4-4k-fast-commit-crash-badsecond | 103 |
| ext4-4k-fast-commit-crash-notail | 103 |
| ext4-4k-fast-commit-tune2fs-crash | 103 |
| ext4-4k-inv-fastcommit-001 | 103 |
| ext4-4k-inv-fastcommit-002 | 103 |
| ext4-4k-inv-fastcommit-003 | 103 |
| ext4-4k-inv-fastcommit-004 | 103 |
| ext4-4k-inv-fastcommit-005 | 103 |
| ext4-4k-inv-fastcommit-006 | 103 |
| ext4-4k-inv-fastcommit-007 | 103 |
| ext4-4k-inv-fastcommit-008 | 103 |
| ext4-4k-inv-htree-011 | 103 |
| ext4-4k-inv-journal-004 | 103 |
| ext4-4k-inv-journal-005 | 103 |
| ext4-4k-inv-quota-001 | 103 |
| ext4-4k-mmp-edit | 103 |
| ext4-4k-no-csum | 103 |
| ext4-4k-no-flex-bg-stride | 103 |
| ext4-4k-quota-big | 103 |
| ext4-4k-quota-disable-int | 103 |
| ext4-4k-quota-project-noprj | 103 |
| ext4-4k-edit-sb | 102 |
| ext4-4k-fast-commit-tune2fs | 102 |
| ext4-4k-hash-seed-zero | 102 |
| ext4-4k-inv-alloc-010 | 102 |
| ext4-4k-inv-alloc-012 | 102 |
| ext4-4k-inv-alloc-013 | 102 |
| ext4-4k-inv-alloc-017 | 102 |
| ext4-4k-inv-alloc-021 | 102 |
| ext4-4k-inv-inodes-007 | 102 |
| ext4-4k-inv-inodes-008 | 102 |
| ext4-4k-inv-layout-018 | 102 |
| ext4-4k-inv-layout-020 | 102 |
| ext4-4k-inv-layout-021 | 102 |
| ext4-4k-inv-layout-022 | 102 |
| ext4-4k-inv-layout-023 | 102 |
| ext4-4k-inv-layout-030 | 102 |
| ext4-4k-inv-state-004 | 102 |
| ext4-4k-inv-superblock-010 | 102 |
| ext4-4k-meta-bg-resize | 102 |
| ext4-4k-quota-hide-int | 102 |
| ext4-4k-quota-usr | 102 |
| ext4-4k-uninit-bg-noflex | 102 |
| ext4-4k-ea-inode-orphan-list-2 | 101 |
| ext4-4k-fast-commit-csum-v2 | 101 |
| ext4-4k-fast-commit-lazy | 101 |
| ext4-4k-groups-backup-mount | 101 |
| ext4-4k-groups-badblocks | 101 |
| ext4-4k-inv-convert-001 | 101 |
| ext4-4k-resize-int-itable | 101 |
| ext4-4k-state-journal-abort | 101 |
| ext4-4k-ea-inode-big-value | 100 |
| ext4-4k-encrypt-ioctl | 100 |
| ext4-4k-fast-commit-i128-replay | 100 |
| ext4-4k-fast-commit-minjournal | 100 |
| ext4-4k-inv-inodes-019 | 100 |
| ext4-4k-inv-state-003 | 100 |
| ext4-4k-quota-edit | 100 |
| ext4-4k-quota-zero-entry | 100 |
| ext4-4k-resize-int-edit | 100 |
| ext4-4k-encrypt-cleared | 99 |
| ext4-4k-fuse2fs-acl | 99 |
| ext4-4k-inv-mmp-004 | 99 |
| ext4-4k-inv-mmp-005 | 99 |
| ext4-4k-inv-state-010 | 99 |
| ext4-4k-inv-xattr-007 | 99 |
| ext4-4k-kernel-5-10-casefold | 99 |
| ext4-4k-mmp | 99 |
| ext4-4k-mmp-fsck | 99 |
| ext4-4k-no-huge-file | 99 |
| ext4-4k-project | 99 |
| ext4-4k-sparse-super2-unsorted | 99 |
| ext4-4k-state-errors-orphan-list | 99 |
| ext4-4k-verity-edit | 99 |
| ext4-1k-e2fsprogs-1-42-journal-2g | 98 |
| ext4-1k-mmp | 98 |
| ext4-4k-convert-off | 98 |
| ext4-4k-edit-bg | 98 |
| ext4-4k-fast-commit | 98 |
| ext4-4k-groups-edit | 98 |
| ext4-4k-inv-extents-009 | 98 |
| ext4-4k-inv-journal-028 | 98 |
| ext4-4k-inv-journal-032 | 98 |
| ext4-4k-inv-state-001 | 98 |
| ext4-4k-inv-state-002 | 98 |
| ext4-4k-inv-state-006 | 98 |
| ext4-4k-inv-state-011 | 98 |
| ext4-4k-journal-tid-wrap | 98 |
| ext4-4k-meta-bg | 98 |
| ext4-4k-mmp-300-crash | 98 |
| ext4-4k-mmp-edit-big | 98 |
| ext4-4k-mmp-interval-300 | 98 |
| ext4-4k-mmp-interval-low | 98 |
| ext4-4k-mmp-interval-runtime | 98 |
| ext4-4k-quota-none | 98 |
| ext4-4k-sb-limits | 98 |
| ext4-4k-want-extra-isize-120 | 98 |
| ext4-1k-desc1024 | 97 |
| ext4-1k-e2fsprogs-1-41 | 97 |
| ext4-4k-casefold-nofallback | 97 |
| ext4-4k-convert-csum | 97 |
| ext4-4k-imagic | 97 |
| ext4-4k-inv-inodes-021 | 97 |
| ext4-4k-meta-bg-no64 | 97 |
| ext4-4k-mmp-crash | 97 |
| ext4-4k-orphan-file-unwritten | 97 |
| ext4-4k-quota-blockmap | 97 |
| ext4-4k-recovery-stale-blocks | 97 |
| ext4-4k-recovery-stale-tx | 97 |
| ext4-4k-state-errors | 97 |
| ext4-4k-state-orphan-list | 97 |
| ext4-4k-state-orphan-list-2 | 97 |
| ext4-4k-swap-boot | 97 |
| ext4-4k-badblocks-int1 | 96 |
| ext4-4k-casefold-strict | 96 |
| ext4-4k-convert-dirindex-off | 96 |
| ext4-4k-desc128 | 96 |
| ext4-4k-ea-inode-blockmap | 96 |
| ext4-4k-edit-htree | 96 |
| ext4-4k-inode4096 | 96 |
| ext4-4k-inv-journal-009 | 96 |
| ext4-4k-inv-journal-027 | 96 |
| ext4-4k-inv-journal-029 | 96 |
| ext4-4k-inv-journal-030 | 96 |
| ext4-4k-journal-async-crash | 96 |
| ext4-4k-journal-debugfs-more | 96 |
| ext4-4k-kernel-3-16 | 96 |
| ext4-4k-kernel-3-6-mmp | 96 |
| ext4-4k-max-file | 96 |
| ext4-4k-no-64bit-recovery | 96 |
| ext4-4k-no-dir-index | 96 |
| ext4-4k-orphan-file-max | 96 |
| ext4-4k-recovery-torn-commit | 96 |
| ext4-4k-recovery-uuid-mismatch | 96 |
| ext4-4k-resize-max | 96 |
| ext4-4k-sb-blank | 96 |
| ext4-4k-state-errors-no-record | 96 |
| ext4-4k-volume-short | 96 |
| ext4-1k-bigalloc-meta-bg | 95 |
| ext4-1k-resize-max | 95 |
| ext4-4k-edit-fc-tags | 95 |
| ext4-4k-fc-debug-force | 95 |
| ext4-4k-inv-alloc-004 | 95 |
| ext4-4k-inv-journal-015 | 95 |
| ext4-4k-inv-layout-019 | 95 |
| ext4-4k-journal-data-recovery | 95 |
| ext4-4k-journal-v1 | 95 |
| ext4-4k-kernel-3-16-no64 | 95 |
| ext4-4k-kernel-4-19-i128 | 95 |
| ext4-4k-kernel-5-10-orphan-symlink | 95 |
| ext4-4k-lostfound-file | 95 |
| ext4-4k-max-ipg | 95 |
| ext4-4k-no-64bit | 95 |
| ext4-4k-orphan-file-big | 95 |
| ext4-4k-orphan-file-empty | 95 |
| ext4-4k-shared-blocks | 95 |
| ext4-4k-verity-cleared | 95 |
| ext4-1k-no-large-file | 94 |
| ext4-1k-nojournal-edit-more | 94 |
| ext4-4k-badblocks-int2 | 94 |
| ext4-4k-convert-csum-int | 94 |
| ext4-4k-csum-off | 94 |
| ext4-4k-csum-seed-off | 94 |
| ext4-4k-edit-iblocks-high | 94 |
| ext4-4k-fast-commit-no-csum-replay | 94 |
| ext4-4k-inv-inline-003 | 94 |
| ext4-4k-inv-journal-010 | 94 |
| ext4-4k-inv-journal-011 | 94 |
| ext4-4k-inv-journal-012 | 94 |
| ext4-4k-inv-journal-019 | 94 |
| ext4-4k-inv-mmp-001 | 94 |
| ext4-4k-inv-mmp-002 | 94 |
| ext4-4k-inv-mmp-003 | 94 |
| ext4-4k-journal-async | 94 |
| ext4-4k-journal-lazy | 94 |
| ext4-4k-kernel-5-10-journal-clean | 94 |
| ext4-4k-mmp-block0 | 94 |
| ext4-4k-mmp-removed | 94 |
| ext4-4k-no-64bit-edit | 94 |
| ext4-4k-no-csum-edit-htree | 94 |
| ext4-4k-no-extra-isize | 94 |
| ext4-4k-no-flex-bg | 94 |
| ext4-4k-orphan-file-small | 94 |
| ext4-4k-read-only | 94 |
| ext4-4k-recovery-bad-first | 94 |
| ext4-4k-sb-names-utf8 | 94 |
| ext4-4k-sb-time-2038 | 94 |
| ext4-4k-stable-inodes | 94 |
| ext4-4k-state-error-count-stale | 94 |
| ext4-4k-state-errors-fsck | 94 |
| ext4-4k-state-needs-recovery-empty | 94 |
| ext4-4k-uuid-change | 94 |
| ext4-4k-verity-int | 94 |
| ext4-4k-convert-journal | 93 |
| ext4-4k-ea-inode-no-csum | 93 |
| ext4-4k-inline-nojournal-edit | 93 |
| ext4-4k-inv-dir-014 | 93 |
| ext4-4k-inv-dir-015 | 93 |
| ext4-4k-inv-journal-003 | 93 |
| ext4-4k-inv-journal-013 | 93 |
| ext4-4k-journal-readded | 93 |
| ext4-4k-no-csum-seed | 93 |
| ext4-4k-orphan-file-csum-later | 93 |
| ext4-4k-resize | 93 |
| ext4-4k-state-freeze | 93 |
| ext4-4k-state-orphan-present-empty | 93 |
| ext4-4k-state-recovery-one | 93 |
| ext4-4k-edit-fc-crc | 92 |
| ext4-4k-edit-fc-midblock | 92 |
| ext4-4k-edit-fc-rereplay | 92 |
| ext4-4k-fast-commit-replay-2 | 92 |
| ext4-4k-inline-i128 | 92 |
| ext4-4k-no-filetype | 92 |
| ext4-4k-no-lostfound | 92 |
| ext4-4k-no-sparse-super | 92 |
| ext4-4k-packed-meta | 92 |
| ext4-1k-e2fsprogs-1-42-meta-bg | 91 |
| ext4-4k-bigalloc-c256m | 91 |
| ext4-4k-e2fsprogs-1-45 | 91 |
| ext4-4k-no-csum-jcsum-v1 | 91 |
| ext4-4k-project-i128 | 91 |
| ext4-4k-state-full | 91 |
| ext4-4k-journal-debugfs-no-commit | 90 |
| ext4-4k-journal-removed | 90 |
| ext4-4k-nojournal-quota-crash | 90 |
| ext4-64k-blocks | 90 |
| ext4-64k-inline-big-inode | 90 |
| ext4-4k-no-csum-mmp | 89 |
| ext4-1k-extent-max | 88 |
| ext4-4k-e2fsprogs-1-42 | 88 |
| ext4-4k-hurd | 88 |
| ext4-4k-inv-journal-024 | 88 |
| ext4-4k-kernel-2-6-28-journal | 88 |
| ext4-4k-meta-bg-uninit-bg | 88 |
| ext4-4k-recovery-bad-commit | 88 |
| ext4-4k-casefold-badflags | 87 |
| ext4-4k-journal-debugfs-commit-id | 87 |
| ext4-64k-encrypt | 87 |
| ext4-1k-inv-layout-025 | 86 |
| ext4-4k-e2fsprogs-1-41-resize-int | 86 |
| ext4-4k-inv-journal-014 | 86 |
| ext4-4k-no-large-file | 86 |
| ext4-4k-os-freebsd | 86 |
| ext4-4k-sb-names | 86 |
| ext4-64k-e2fsprogs-1-41-htree | 86 |
| ext4-4k-csum-seed-no-csum | 85 |
| ext4-4k-e2fsprogs-1-42-quota | 85 |
| ext4-4k-inv-alloc-005 | 85 |
| ext4-4k-no-csum-recovery | 85 |
| ext4-4k-state-journal-abort-early | 85 |
| ext4-4k-ext3 | 84 |
| ext4-4k-journal-no64 | 84 |
| ext4-4k-journal-removed-recover | 84 |
| ext4-4k-nojournal-crash | 84 |
| ext4-4k-no-resize-inode | 83 |
| ext4-4k-uninit-bg-no64 | 83 |
| ext4-4k-fast-commit-journal-v1 | 82 |
| ext4-4k-hurd-huge | 82 |
| ext4-4k-edit-dir | 81 |
| ext4-4k-inv-layout-024 | 81 |
| ext4-4k-nojournal | 81 |
| ext4-4k-convert | 80 |
| ext4-4k-uninit-bg | 80 |
| ext4-4k-hurd-i256-project | 79 |
| ext4-4k-inv-alloc-018 | 79 |
| ext4-4k-e2fsprogs-1-42-owner | 78 |
| ext4-4k-inv-owner-001 | 77 |
| ext4-64k-no-csum | 77 |
| ext4-4k-e2fsprogs-1-42-journal-removed | 76 |
| ext4-4k-hurd-i256 | 76 |
| ext4-64k-e2fsprogs-1-41 | 75 |
| ext4-4k-kernel-3-6-hurd | 73 |
| ext4-4k-hurd-64bit | 72 |
| ext4-4k-convert-isize-int2 | 68 |
| ext4-4k-convert-isize-int1 | 66 |
| ext4-4k-edit-bpg-low | 62 |
| ext4-4k-fast-commit-fsck-int | 60 |
| ext4-4k-edit-bpg8 | 57 |
| ext4-4k-rev0 | 56 |
| ext4-4k-rev0-features | 56 |
| ext4-4k-inv-alloc-001 | 53 |
| ext4-4k-inv-alloc-006 | 53 |
| ext4-4k-inv-layout-008 | 53 |
| ext4-4k-inv-csum-002 | 52 |
| ext4-4k-inv-layout-001 | 52 |
| ext4-4k-inv-layout-002 | 52 |
| ext4-4k-inv-inodes-023 | 48 |
| ext4-4k-inv-csum-004 | 45 |
| ext4-4k-inv-journal-001 | 45 |
| ext4-4k-mkfs-rewrite-sb | 45 |
| ext4-64k-inv-layout-032 | 44 |
| ext4-4k-inv-journal-018 | 43 |
| ext4-1k-inv-layout-004 | 19 |
| ext4-4k-inv-layout-003 | 19 |
| ext4-4k-inv-layout-005 | 19 |
| ext4-4k-inv-layout-006 | 19 |
| ext4-4k-inv-layout-007 | 19 |
| ext4-4k-inv-layout-009 | 19 |
| ext4-4k-inv-layout-013 | 19 |
| ext4-4k-inv-layout-014 | 19 |
| ext4-4k-inv-layout-026 | 19 |
| ext4-4k-inv-layout-031 | 19 |
| ext4-4k-inv-superblock-002 | 19 |
| ext4-4k-inv-superblock-003 | 19 |
| ext4-4k-inv-superblock-005 | 19 |
| ext4-4k-inv-superblock-001 | 18 |

## Uncovered forms with a case rule (the next gap fixtures)

Writer-produced first; each line: id, origin, scope, rule, form.


## Uncovered forms without a case rule (0)

These need a fixture built for them whose log introduces them (or a richer tally).

