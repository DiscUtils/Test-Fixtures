# xfs coverage report

Forms contained in a fixture against forms listed (catalog/xfs/checklist.tsv, made by tools/corpus/common/checklist.py). `tally`: a fixture's image satisfies the form's case rule (catalog/xfs/case-rules.tsv); `proven`: a per-case trigger and proof proved it in a fixture; `claimed`: only a build log introduces it.

**Total: 415 of 608 forms contained (68%).**

## By kind

| | listed | contained | tally | proven | claimed | with a rule | not tallied (`-`) |
|---|---:|---:|---:|---:|---:|---:|---:|
| case | 241 | 241 (100%) | 239 | 0 | 2 | 239 | 2 |
| invariant | 367 | 174 (47%) | 0 | 0 | 174 | 0 | 0 |

## By origin

| | listed | contained | tally | proven | claimed | with a rule | not tallied (`-`) |
|---|---:|---:|---:|---:|---:|---:|---:|
| broken | 367 | 174 (47%) | 0 | 0 | 174 | 0 | 0 |
| field-edit | 51 | 51 (100%) | 50 | 0 | 1 | 50 | 1 |
| old | 6 | 6 (100%) | 6 | 0 | 0 | 6 | 0 |
| writer | 184 | 184 (100%) | 183 | 0 | 1 | 183 | 1 |

## By scope

| | listed | contained | tally | proven | claimed | with a rule | not tallied (`-`) |
|---|---:|---:|---:|---:|---:|---:|---:|
| object | 397 | 250 (63%) | 119 | 0 | 131 | 119 | 0 |
| volume | 211 | 165 (78%) | 120 | 0 | 45 | 120 | 2 |

## By area

| | listed | contained | tally | proven | claimed | with a rule | not tallied (`-`) |
|---|---:|---:|---:|---:|---:|---:|---:|
| attr | 78 | 58 (74%) | 34 | 0 | 24 | 34 | 0 |
| dir | 97 | 68 (70%) | 33 | 0 | 35 | 33 | 0 |
| file | 64 | 50 (78%) | 26 | 0 | 24 | 26 | 0 |
| inode | 75 | 40 (53%) | 18 | 0 | 22 | 18 | 0 |
| log | 147 | 107 (73%) | 69 | 0 | 38 | 69 | 2 |
| metadir | 11 | 5 (45%) | 2 | 0 | 3 | 2 | 0 |
| quota | 6 | 2 (33%) | 2 | 0 | 0 | 2 | 0 |
| rt | 38 | 21 (55%) | 17 | 0 | 4 | 17 | 0 |
| shared | 7 | 5 (71%) | 3 | 0 | 2 | 3 | 0 |
| volume | 85 | 59 (69%) | 35 | 0 | 24 | 35 | 0 |

## Forms per fixture

| fixture | forms |
|---|---:|
| xfs-4k-default | 58 |
| xfs-4k-attr-dir | 34 |
| xfs-4k-dirty-many | 34 |
| xfs-4k-trees | 24 |
| xfs-4k-v4 | 24 |
| xfs-4k-ci | 23 |
| xfs-4k-dirty | 23 |
| xfs-4k-many-links | 23 |
| xfs-4k-plain-forms | 23 |
| xfs-1k-blocks | 22 |
| xfs-4k-bmap | 22 |
| xfs-4k-edit-attr | 22 |
| xfs-4k-inv-bmap-027-0 | 22 |
| xfs-4k-inv-bmap-035-0 | 22 |
| xfs-4k-inv-inode-001-0 | 22 |
| xfs-512-v4 | 22 |
| xfs-1k-huge | 21 |
| xfs-4k-dir-node-level2 | 21 |
| xfs-4k-edit-inode | 21 |
| xfs-4k-edit-late | 21 |
| xfs-4k-inv-bmap-005-0 | 21 |
| xfs-4k-inv-dir-015-0 | 21 |
| xfs-4k-inv-dir-022-0 | 21 |
| xfs-4k-inv-dir-032-0 | 21 |
| xfs-4k-inv-dir-035-0 | 21 |
| xfs-4k-inv-dir-042-0 | 21 |
| xfs-4k-inv-inode-012-0 | 21 |
| xfs-4k-inv-inode-086-0 | 21 |
| xfs-4k-inv-inv-dir-002-0 | 21 |
| xfs-4k-inv-inv-dir-022-0 | 21 |
| xfs-4k-inv-sb-041-0 | 21 |
| xfs-4k-no-parent | 21 |
| xfs-4k-v5-no-ftype | 21 |
| xfs-512-inv-attr-024-0 | 21 |
| xfs-1k-inv-symlink-010-0 | 20 |
| xfs-4k-dirblk | 20 |
| xfs-4k-dirty-intents | 20 |
| xfs-4k-dirty-quota | 20 |
| xfs-4k-inv-attr-007-0 | 20 |
| xfs-4k-inv-attr-008-0 | 20 |
| xfs-4k-inv-attr-011-0 | 20 |
| xfs-4k-inv-attr-032-0 | 20 |
| xfs-4k-inv-attr-036-0 | 20 |
| xfs-4k-inv-attr-049-0 | 20 |
| xfs-4k-inv-bmap-001-0 | 20 |
| xfs-4k-inv-bmap-003-0 | 20 |
| xfs-4k-inv-bmap-005-1 | 20 |
| xfs-4k-inv-bmap-007-0 | 20 |
| xfs-4k-inv-bmap-020-0 | 20 |
| xfs-4k-inv-bmap-031-0 | 20 |
| xfs-4k-inv-bmap-032-0 | 20 |
| xfs-4k-inv-bmap-033-0 | 20 |
| xfs-4k-inv-dir-003-0 | 20 |
| xfs-4k-inv-dir-009-0 | 20 |
| xfs-4k-inv-dir-028-1 | 20 |
| xfs-4k-inv-dir-029-0 | 20 |
| xfs-4k-inv-dir-050-0 | 20 |
| xfs-4k-inv-dir-051-0 | 20 |
| xfs-4k-inv-inode-006-0 | 20 |
| xfs-4k-inv-inode-014-0 | 20 |
| xfs-4k-inv-inode-032-0 | 20 |
| xfs-4k-inv-inode-072-0 | 20 |
| xfs-4k-inv-inv-dir-016-0 | 20 |
| xfs-4k-inv-inv-dir-017-0 | 20 |
| xfs-4k-inv-inv-dir-019-0 | 20 |
| xfs-4k-inv-inv-dir-047-0 | 20 |
| xfs-4k-inv-inv-dir-071-0 | 20 |
| xfs-4k-inv-log-085-0 | 20 |
| xfs-4k-inv-sb-009-0 | 20 |
| xfs-4k-inv-symlink-002-0 | 20 |
| xfs-4k-inv-zoned-002-0 | 20 |
| xfs-4k-inv-zoned-006-0 | 20 |
| xfs-4k-inv-zoned-024-0 | 20 |
| xfs-4k-leftovers | 20 |
| xfs-4k-log-append-maps | 20 |
| xfs-4k-log-torn | 20 |
| xfs-4k-rtgroups-odd | 20 |
| xfs-4k-v4-rt | 20 |
| xfs-4k-dirty-orphans | 19 |
| xfs-4k-dirty-rtgroups | 19 |
| xfs-4k-edit-attr-fixed | 19 |
| xfs-4k-inv-acl-001-0 | 19 |
| xfs-4k-inv-acl-002-0 | 19 |
| xfs-4k-inv-attr-001-0 | 19 |
| xfs-4k-inv-attr-010-0 | 19 |
| xfs-4k-inv-attr-010-1 | 19 |
| xfs-4k-inv-attr-013-0 | 19 |
| xfs-4k-inv-attr-023-0 | 19 |
| xfs-4k-inv-attr-031-0 | 19 |
| xfs-4k-inv-attr-041-0 | 19 |
| xfs-4k-inv-attr-046-0 | 19 |
| xfs-4k-inv-attr-048-0 | 19 |
| xfs-4k-inv-bmap-006-0 | 19 |
| xfs-4k-inv-bmap-009-0 | 19 |
| xfs-4k-inv-bmap-018-1 | 19 |
| xfs-4k-inv-bmap-022-0 | 19 |
| xfs-4k-inv-bmap-023-0 | 19 |
| xfs-4k-inv-bmap-028-0 | 19 |
| xfs-4k-inv-dir-004-0 | 19 |
| xfs-4k-inv-dir-010-0 | 19 |
| xfs-4k-inv-dir-013-0 | 19 |
| xfs-4k-inv-dir-041-0 | 19 |
| xfs-4k-inv-dir-042-1 | 19 |
| xfs-4k-inv-inobt-002-0 | 19 |
| xfs-4k-inv-inode-003-0 | 19 |
| xfs-4k-inv-inode-004-0 | 19 |
| xfs-4k-inv-inode-009-0 | 19 |
| xfs-4k-inv-inode-011-0 | 19 |
| xfs-4k-inv-inode-015-0 | 19 |
| xfs-4k-inv-inode-018-0 | 19 |
| xfs-4k-inv-inode-033-0 | 19 |
| xfs-4k-inv-inode-035-0 | 19 |
| xfs-4k-inv-inode-067-0 | 19 |
| xfs-4k-inv-inode-075-0 | 19 |
| xfs-4k-inv-inode-075-5 | 19 |
| xfs-4k-inv-inode-077-0 | 19 |
| xfs-4k-inv-inv-dir-001-0 | 19 |
| xfs-4k-inv-inv-dir-003-0 | 19 |
| xfs-4k-inv-inv-dir-004-0 | 19 |
| xfs-4k-inv-inv-dir-005-0 | 19 |
| xfs-4k-inv-inv-dir-005-2 | 19 |
| xfs-4k-inv-inv-dir-007-0 | 19 |
| xfs-4k-inv-inv-dir-007-4 | 19 |
| xfs-4k-inv-inv-dir-010-0 | 19 |
| xfs-4k-inv-inv-dir-010-2 | 19 |
| xfs-4k-inv-inv-dir-023-0 | 19 |
| xfs-4k-inv-inv-dir-037-0 | 19 |
| xfs-4k-inv-inv-dir-063-0 | 19 |
| xfs-4k-inv-inv-dir-070-0 | 19 |
| xfs-4k-inv-log-077-0 | 19 |
| xfs-4k-inv-log-079-0 | 19 |
| xfs-4k-inv-metadir-003-0 | 19 |
| xfs-4k-inv-reflink-027-0 | 19 |
| xfs-4k-inv-sb-008-0 | 19 |
| xfs-4k-inv-sb-015-0 | 19 |
| xfs-4k-inv-sb-079-0 | 19 |
| xfs-4k-inv-special-001-0 | 19 |
| xfs-4k-inv-symlink-009-0 | 19 |
| xfs-4k-log-append | 19 |
| xfs-4k-log-append-reuse | 19 |
| xfs-4k-log-append-rt | 19 |
| xfs-4k-log-append-xattrs | 19 |
| xfs-4k-rt-ext28k | 19 |
| xfs-4k-rt-full | 19 |
| xfs-64k-blocks | 19 |
| xfs-1k-bmap | 18 |
| xfs-4k-attr-scattered | 18 |
| xfs-4k-dirty-regions | 18 |
| xfs-4k-inv-attr-002-0 | 18 |
| xfs-4k-inv-attr-003-0 | 18 |
| xfs-4k-inv-attr-005-0 | 18 |
| xfs-4k-inv-attr-006-0 | 18 |
| xfs-4k-inv-attr-006-1 | 18 |
| xfs-4k-inv-attr-006-3 | 18 |
| xfs-4k-inv-attr-010-5 | 18 |
| xfs-4k-inv-attr-014-0 | 18 |
| xfs-4k-inv-attr-014-2 | 18 |
| xfs-4k-inv-attr-022-0 | 18 |
| xfs-4k-inv-attr-043-0 | 18 |
| xfs-4k-inv-dir-053-0 | 18 |
| xfs-4k-inv-inode-049-0 | 18 |
| xfs-4k-inv-inode-106-0 | 18 |
| xfs-4k-inv-inv-dir-012-0 | 18 |
| xfs-4k-inv-log-026-0 | 18 |
| xfs-4k-inv-log-065-0 | 18 |
| xfs-4k-inv-log-086-0 | 18 |
| xfs-4k-inv-log-089-0 | 18 |
| xfs-4k-inv-log-097-0 | 18 |
| xfs-4k-inv-log-098-0 | 18 |
| xfs-4k-inv-log-100-0 | 18 |
| xfs-4k-inv-log-128-0 | 18 |
| xfs-4k-inv-log-151-0 | 18 |
| xfs-4k-inv-metadir-083-0 | 18 |
| xfs-4k-inv-sb-014-0 | 18 |
| xfs-4k-inv-sb-016-0 | 18 |
| xfs-4k-inv-sb-036-0 | 18 |
| xfs-4k-inv-sb-047-0 | 18 |
| xfs-4k-inv-sb-067-0 | 18 |
| xfs-4k-inv-symlink-001-0 | 18 |
| xfs-4k-inv-symlink-004-0 | 18 |
| xfs-4k-inv-symlink-005-0 | 18 |
| xfs-4k-inv-symlink-005-1 | 18 |
| xfs-4k-inv-symlink-006-0 | 18 |
| xfs-4k-quota | 18 |
| xfs-4k-rtgroups | 18 |
| xfs-4k-zoned-gaps | 18 |
| xfs-4k-ci-twins | 17 |
| xfs-4k-dir-empty-block | 17 |
| xfs-4k-dir-large | 17 |
| xfs-4k-dirty-one-cycle | 17 |
| xfs-4k-dirty-wrapped | 17 |
| xfs-4k-edit-orphans-lost | 17 |
| xfs-4k-inv-dir-001-0 | 17 |
| xfs-4k-inv-metadir-002-0 | 17 |
| xfs-4k-inv-rmap-025-0 | 17 |
| xfs-4k-inv-sb-001-0 | 17 |
| xfs-4k-inv-sb-023-0 | 17 |
| xfs-4k-log-append-done | 17 |
| xfs-4k-log-append-items | 17 |
| xfs-4k-log-hole | 17 |
| xfs-4k-no-nrext64 | 17 |
| xfs-4k-stripe | 17 |
| xfs-4k-upgraded | 17 |
| xfs-4k-v4-bits | 17 |
| xfs-4k-zoned-internal | 17 |
| xfs-4k-attr-255 | 16 |
| xfs-4k-dirty-32bit | 16 |
| xfs-4k-dirty-dirblk | 16 |
| xfs-4k-dirty-growfs-rt | 16 |
| xfs-4k-dirty-small-fields | 16 |
| xfs-4k-edit-dir | 16 |
| xfs-4k-extlog | 16 |
| xfs-4k-inode1k | 16 |
| xfs-4k-inv-log-071-0 | 16 |
| xfs-4k-inv-sb-038-0 | 16 |
| xfs-4k-log-torn-tail | 16 |
| xfs-4k-rt-split-extent | 16 |
| xfs-4k-rtgroups-meta-uuid | 16 |
| xfs-4k-short-ag | 16 |
| xfs-4k-zoned | 16 |
| xfs-4k-dirty-256k | 15 |
| xfs-4k-dirty-meta-uuid | 15 |
| xfs-4k-dirty-old-kernel | 15 |
| xfs-4k-dirty-split | 15 |
| xfs-4k-edit-inode-fixed | 15 |
| xfs-4k-edit-orphan-fifo | 15 |
| xfs-4k-edit-sb | 15 |
| xfs-4k-ftype-moved | 15 |
| xfs-4k-inv-ag-002-0 | 15 |
| xfs-4k-inv-log-112-0 | 15 |
| xfs-4k-inv-log-131-0 | 15 |
| xfs-4k-kernel-2-6-12 | 15 |
| xfs-4k-label12 | 15 |
| xfs-4k-log-crc-pad | 15 |
| xfs-4k-log-old-mkfs | 15 |
| xfs-4k-no-bigtime | 15 |
| xfs-4k-rt | 15 |
| xfs-4k-rt-bitmap | 15 |
| xfs-4k-rtgroups-count | 15 |
| xfs-4k-sector4k | 15 |
| xfs-4k-short-ag-grown | 15 |
| xfs-4k-v4-ci | 15 |
| xfs-4k-dirblk-split | 14 |
| xfs-4k-dirty-extlog | 14 |
| xfs-4k-full-ag | 14 |
| xfs-4k-inv-ag-001-0 | 14 |
| xfs-4k-inv-inobt-017-0 | 14 |
| xfs-4k-inv-log-007-0 | 14 |
| xfs-4k-inv-log-009-0 | 14 |
| xfs-4k-inv-log-017-0 | 14 |
| xfs-4k-inv-log-020-0 | 14 |
| xfs-4k-inv-log-022-0 | 14 |
| xfs-4k-inv-log-023-0 | 14 |
| xfs-4k-inv-log-024-0 | 14 |
| xfs-4k-inv-log-034-0 | 14 |
| xfs-4k-inv-log-035-0 | 14 |
| xfs-4k-inv-log-055-0 | 14 |
| xfs-4k-inv-log-056-0 | 14 |
| xfs-4k-inv-log-102-0 | 14 |
| xfs-4k-inv-log-108-0 | 14 |
| xfs-4k-inv-log-109-0 | 14 |
| xfs-4k-inv-log-111-0 | 14 |
| xfs-4k-inv-log-133-0 | 14 |
| xfs-4k-inv-log-147-0 | 14 |
| xfs-4k-inv-sb-007-0 | 14 |
| xfs-4k-log-admin-uuid | 14 |
| xfs-4k-log-append-efi | 14 |
| xfs-4k-log-append-unmount | 14 |
| xfs-4k-log-torn-only | 14 |
| xfs-4k-odd-ag | 14 |
| xfs-4k-rtgroups-max | 14 |
| xfs-4k-rtgroups-min | 14 |
| xfs-4k-sunit-moved | 14 |
| xfs-64k-sector32k | 14 |
| xfs-4k-dirty-growfs | 13 |
| xfs-4k-dirty-rt | 13 |
| xfs-4k-dirty-small-record | 13 |
| xfs-4k-edit-ro-compat | 13 |
| xfs-4k-edit-sb-inprogress | 13 |
| xfs-4k-inode2k | 13 |
| xfs-4k-inv-log-021-0 | 13 |
| xfs-4k-inv-log-105-0 | 13 |
| xfs-4k-inv-log-108-1 | 13 |
| xfs-4k-inv-sb-003-0 | 13 |
| xfs-4k-log-cycle-max | 13 |
| xfs-4k-log-edit | 13 |
| xfs-4k-log-end | 13 |
| xfs-4k-log-irix | 13 |
| xfs-4k-log-max | 13 |
| xfs-4k-log-sizes | 13 |
| xfs-4k-log-su256k | 13 |
| xfs-4k-long-extent | 13 |
| xfs-4k-meta-uuid | 13 |
| xfs-4k-needsrepair | 13 |
| xfs-4k-no-metadir | 13 |
| xfs-4k-quota-bigtime | 13 |
| xfs-4k-quota-project | 13 |
| xfs-4k-rtgroups-many | 13 |
| xfs-4k-short-volume | 13 |
| xfs-4k-v4-edit-inode | 13 |
| xfs-4k-v4-edit-sb-morebits | 13 |
| xfs-4k-xfsprogs-1-3-0 | 13 |
| xfs-4k-dirty-big-counts | 12 |
| xfs-4k-fresh | 12 |
| xfs-4k-growfs | 12 |
| xfs-4k-inv-log-012-0 | 12 |
| xfs-4k-inv-log-130-0 | 12 |
| xfs-4k-inv-sb-004-0 | 12 |
| xfs-4k-log-append-empty | 12 |
| xfs-4k-log-append-minimal | 12 |
| xfs-4k-log-append-uuid | 12 |
| xfs-4k-quota-one-block | 12 |
| xfs-4k-quota-removed | 12 |
| xfs-4k-quota-user | 12 |
| xfs-4k-v4-log2-admin | 12 |
| xfs-4k-dirty-swapext | 11 |
| xfs-4k-dirty-v4-log1 | 11 |
| xfs-4k-log-append-efi-none | 11 |
| xfs-4k-log-zeroed | 11 |
| xfs-4k-single-ag | 11 |
| xfs-4k-v4-attr1 | 11 |
| xfs-4k-v4-edit-sb-misplaced | 11 |
| xfs-4k-v4-quota-group | 11 |
| xfs-1k-inv-sb-011-0 | 10 |
| xfs-4k-dirty-quotaoff | 10 |
| xfs-4k-inode256-v4 | 10 |
| xfs-4k-v4-log1 | 10 |
| xfs-4k-v4-no-attr-bit | 10 |
| xfs-4k-v4-edit-sb-fixed | 9 |
| xfs-4k-v4-log-append | 9 |
| xfs-4k-dirty-v4 | 8 |
| xfs-4k-inv-sb-002-0 | 1 |
| xfs-4k-inv-sb-012-0 | 1 |
| xfs-4k-inv-sb-013-0 | 1 |
| xfs-4k-inv-sb-025-0 | 1 |
| xfs-4k-inv-sb-084-0 | 1 |

## Uncovered forms with a case rule (the next gap fixtures)

Writer-produced first; each line: id, origin, scope, rule, form.


## Uncovered forms without a case rule (193)

These need a fixture built for them whose log introduces them (or a richer tally).

- XFS-INV-ACL-003 (broken): Every ACL entry has ae_perm within 0 to 7 (read, write, execute bits) and ae_pad zero
- XFS-INV-ACL-004 (broken): An ACL attribute (SGI_ACL_FILE, SGI_ACL_DEFAULT) holds an ACL_USER_OBJ, an ACL_GROUP_OBJ and an ACL_OTHER entry, each at least once
- XFS-INV-ACL-005 (broken): An ACL attribute holds at most one ACL_USER_OBJ, one ACL_GROUP_OBJ, one ACL_OTHER and one ACL_MASK entry, and no (tag, ae_id) pair repeats among its ACL_USER...
- XFS-INV-AG-003 (broken): An AGF has magic 'XAGF' (0x58414746), agf_versionnum 1 and agf_seqno equal to its AG number
- XFS-INV-AG-007 (broken): An AGI has magic 'XAGI' (0x58414749), agi_versionnum 1, agi_seqno equal to its AG number, agi_length equal to the AG's block count, agi_level from 1 to the i...
- XFS-INV-AG-008 (broken): On a v5 filesystem an AGI has a valid agi_crc and agi_uuid equal to sb_meta_uuid
- XFS-INV-AG-011 (broken): Every inode on the unlinked chain of AGI bucket i (agi_unlinked[i], then di_next_unlinked of each inode) has an agino with agino % 64 == i, and no agino appe...
- XFS-INV-AG-030 (broken): On a v5 filesystem agfl_magicnum of every AGFL is XFS_AGFL_MAGIC ('XAFL'); a v4 AGFL has no header and is not verified
- XFS-INV-AG-043 (broken): agi_root and (with FINOBT) agi_free_root of an AG are block numbers inside the AG
- XFS-INV-AG-045 (broken): Every agi_unlinked bucket head of an AG is NULLAGINO or an inode number the reader accepts
- XFS-INV-ALLOC-017 (broken): bb_magic of a bnobt block is ABTB (v4) or AB3B (v5), and of a cntbt block ABTC (v4) or AB3C (v5), matching its tree and the filesystem version
- XFS-INV-ALLOC-025 (broken): On v5 the bb_lsn of every btree block, short or long form, is not ahead of the head of the log
- XFS-INV-ATTR-004 (broken): An attr leaf block carries magic 0x3bee (XFS_ATTR3_LEAF_MAGIC) on a v5 filesystem or 0xfbee (XFS_ATTR_LEAF_MAGIC) on a v4 one, and a da node block 0x3ebe or ...
- XFS-INV-ATTR-009 (broken): An attr leaf entry carries the PARENT bit (0x08) only on a filesystem with the parent pointer feature (INCOMPAT_PARENT)
- XFS-INV-ATTR-015 (broken): Two remote attribute entries of one attr fork do not share value blocks: their ranges [valueblk, valueblk + blocks) are disjoint
- XFS-INV-ATTR-029 (broken): Every da node of an attr tree has a level one higher than its children, down to level 0 at the leaves, and the root level equals the tree depth
- XFS-INV-ATTR-034 (broken): The hashval of each attr leaf entry equals the hash of its name (with its value for parent pointers) and the entries stay in hash order
- XFS-INV-ATTR-037 (broken): A v5 remote attribute value block carries rm_uuid equal to the filesystem's sb_meta_uuid and a non-zero rm_owner
- XFS-INV-ATTR-045 (broken): On a v5 filesystem the reserved pad fields of a da node block are zero: info.hdr.pad (offset 10, 2 bytes) in the block header and __pad32 (offset 60, 4 bytes...
- XFS-INV-ATTR-047 (broken): In a logged ATTRI the name and value iovecs have the length xlog_calc_iovec_len(alfi_name_len or alfi_value_len) given by the format, the name passes xfs_att...
- XFS-INV-ATTR-059 (broken): Attribute names are unique within one namespace of an attr fork, and a name contains no NUL byte (xfs_attr_namecheck)
- XFS-INV-ATTR-061 (broken): An attribute leaf block at any file block other than 0 of the attr fork has hdr.count above 0.
- XFS-INV-ATTR-064 (broken): In an attribute leaf block the name/value records of the entries do not overlap one another.
- XFS-INV-BMAP-004 (broken): In an extents-format fork di_nextents equals the number of records stored and does not exceed what the literal area of the fork holds
- XFS-INV-BMAP-008 (broken): The data fork format of a regular file is EXTENTS or BTREE (LOCAL, DEV, UUID and META_BTREE are not allowed on it); format 4 (UUID, IRIX) is never valid and ...
- XFS-INV-BMAP-010 (broken): No two extents, within a file or between files, map the same filesystem block, except written data-fork extents of regular files that share blocks by reflink...
- XFS-INV-BMAP-024 (broken): A bmbt block, in the inode root or a non-root block, has bb_level no larger than the greater of the two forks' maximum bmbt heights (m_bm_maxlevels)
- XFS-INV-BMAP-026 (broken): The unwritten-extent flag (bit 63 of an extent record) is used only when the filesystem has the extent-flag feature (v4 sb_versionnum EXTFLGBIT 0x1000, which...
- XFS-INV-BMAP-034 (broken): A BUI extent's file range (me_startoff, me_len) lies inside the maximum file offset and its block range (me_startblock, me_len) is a valid filesystem or real...
- XFS-INV-BMAP-037 (broken): The bb_leftsib and bb_rightsib of a bmbt block are each NULLFSBLOCK or the number of a valid filesystem block other than the block itself
- XFS-INV-BMAP-046 (broken): The keys of a bmbt interior block or of the bmdr root in an inode are strictly ascending by br_startoff
- XFS-INV-BMAP-050 (broken): A physical block mapped by more than one data-fork extent record (a shared block) is mapped as written, never as unwritten, in each of them
- XFS-INV-BMAP-051 (broken): A bmbt block below the inode root holds at least minrecs (m_bmap_dmnr) records, except a sole direct child of the root (root bb_numrecs 1) whose count exceed...
- XFS-INV-DIR-005 (broken): A shortform directory's di_size is at least the empty shortform header size (6 bytes with 4-byte inode numbers, 10 with 8-byte)
- XFS-INV-DIR-006 (broken): For every linked directory the number of subdirectory entries in it equals the number of '..' entries of other linked directories that point at it (not count...
- XFS-INV-DIR-007 (broken): Every linked inode is named by at least one directory entry, except a directory tree root (sb_rootino, and sb_metadirino with metadir) and, on a filesystem w...
- XFS-INV-DIR-014 (broken): The reserved pad fields of v5 directory block headers (xfs_dir3_data_hdr.pad, xfs_dir3_leaf_hdr.pad and xfs_dir3_free_hdr.pad at 60, xfs_da_blkinfo.pad at 10...
- XFS-INV-DIR-017 (broken): In a leaf1 directory block the bestcount does not exceed the directory size divided by the directory block size
- XFS-INV-DIR-019 (broken): In a node directory every da node child sits one level below its parent: a child da node's level is the parent's level minus 1, and a block reached at level ...
- XFS-INV-DIR-020 (broken): The root da node of a directory has a level below XFS_DA_NODE_MAXDEPTH (5): the node verifier accepts level 5 but the lookup refuses a node at level 5
- XFS-INV-DIR-021 (broken): Every da block reached inside a directory's da btree carries the magic of a da node, a leafn block or a leaf block
- XFS-INV-DIR-024 (broken): A leafn block of a node directory holds at least one leaf entry (hdr.count > 0)
- XFS-INV-DIR-026 (broken): A block-form directory (one extent, one directory block) has di_size equal to the directory block size
- XFS-INV-DIR-036 (broken): Each non-empty bestfree slot of a directory data block has an offset inside the block and names an unused entry (freetag 0xFFFF) whose length equals the slot...
- XFS-INV-DIR-037 (broken): A shortform directory's di_size is at most the size of the data fork: di_forkoff * 8 when di_forkoff is non-zero, else the inode size minus the inode core (1...
- XFS-INV-DIR-052 (broken): Every extent of a directory or attribute fork has its first and last file block at most 0xffffffff
- XFS-INV-DIR-072 (broken): The da root node of a node directory has a count of at least 2: a root left with one child is replaced by that child in the same transaction
- XFS-INV-INOBT-001 (broken): In an inobt or finobt record, the ir_free bit of every hole inode (a clear-bit group of ir_holemask) is set, ir_count equals 64 minus 4 times the number of s...
- XFS-INV-INOBT-003 (broken): The records of an inobt or finobt are in strictly ascending ir_startino order with each chunk (64 inode numbers) ending before the next begins, and a parent ...
- XFS-INV-INOBT-004 (broken): A block of an inobt or finobt has the tree's magic (IABT/IAB3 or FIBT/FIB3), bb_level below inobt_maxlevels, bb_numrecs within the block's record or key capa...
- XFS-INV-INOBT-013 (broken): In each AGI, agi_count equals the sum of ir_count, agi_freecount the sum of ir_freecount, of the records of the inobt, agi_root and agi_level name the inobt'...
- XFS-INV-INOBT-015 (broken): An inode the inobt marks free (ir_free bit set, not a hole) has di_mode 0, and an inode it marks allocated has a non-zero di_mode.
- XFS-INV-INOBT-016 (broken): In a block of the inode btree or free inode btree, bb_leftsib and bb_rightsib are NULLAGBLOCK (0xffffffff) or a valid AG block other than the block itself, a...
- XFS-INV-INOBT-026 (broken): The AGI's agi_pad32 (offset 316, size 4) is zero
- XFS-INV-INOBT-031 (broken): Every allocated inode lies in a chunk that has an inobt record, so freeing an inode finds the record covering it
- XFS-INV-INOBT-035 (broken): Both sibling pointers (bb_leftsib at 8:4, bb_rightsib at 12:4) of an inobt or finobt block are NULLAGBLOCK (0xFFFFFFFF) or the number of a block inside the A...
- XFS-INV-INOBT-037 (broken): The bb_magic (0:4) of an inobt block is IABT (v4) or IAB3 (CRC) and that of a finobt block is FIB3 (CRC only, since no v4 filesystem has a finobt), matching ...
- XFS-INV-INOBT-042 (broken): Every pointer of an interior inobt or finobt block names a block inside the same AG that belongs to the same tree and has bb_level exactly one below its parent.
- XFS-INV-INOBT-043 (broken): Each inobt or finobt block is claimed once: it is not free space, AGFL, inode chunk or another structure block, and exactly one pointer or AGI root reaches it.
- XFS-INV-INOBT-044 (broken): A non-root block of an inobt, finobt, rtrmapbt or rtrefcountbt holds at least the minimum record or key count of its level, except a sole child of an inode-f...
- XFS-INV-INOBT-045 (broken): When an inode cluster holds more than 64 inodes, the inobt records covering it are all present, each starting 64 inodes after the previous one.
- XFS-INV-INOBT-046 (broken): In a sparse inode chunk the ir_holemask holes cover whole inode clusters, so no inode marked present lies in an unbacked cluster.
- XFS-INV-INODE-002 (broken): Every inode slot of an allocated inode chunk that has inode blocks (in a sparse chunk, every slot not under an ir_holemask hole), free or in use, starts with...
- XFS-INV-INODE-005 (broken): A directory or symlink inode with di_size 0 has a link count of 0 (di_nlink at 16:4 on v2/v3, the 16-bit onlink at 6:2 on v1): only unlinked ones are zero le...
- XFS-INV-INODE-008 (broken): The data fork di_format is one of DEV, LOCAL, EXTENTS, BTREE (0-3) or META_BTREE (5), never above 5; the attribute fork di_aformat is LOCAL, EXTENTS or BTREE...
- XFS-INV-INODE-010 (broken): A device, FIFO or socket inode (S_IFBLK, S_IFCHR, S_IFIFO, S_IFSOCK) has di_format DEV
- XFS-INV-INODE-022 (broken): di_next_unlinked (bytes 96:4) of every inode slot in a cluster is NULLAGINO (0xffffffff) or a valid agino of the AG: not below the first inode block, not pas...
- XFS-INV-INODE-036 (broken): An inode's di_nlink equals the number of directory entries (names, plus dot and dotdot back-references of subdirectories) that name it, plus one for each sup...
- XFS-INV-INODE-037 (broken): Every inobt record's chunk of 64 inodes lies inside the AG (ir_startino and ir_startino + 63 are valid agino values) and starts on the inode alignment (at th...
- XFS-INV-INODE-038 (broken): For each inobt record, every inode of the chunk that no ir_holemask hole covers has its ir_free bit set exactly when it is free (di_mode == 0 in its cluster ...
- XFS-INV-INODE-044 (broken): The extent count of a BTREE-format fork is at most the counter maximum: di_nextents 2^31-1 and di_anextents 2^15-1, or di_big_nextents 2^48-1 and di_big_anex...
- XFS-INV-INODE-048 (broken): An inode with di_forkoff zero has no attribute fork: the attr extent count is zero and di_aformat is EXTENTS (2), or 0 only on a free inode (di_mode 0) never...
- XFS-INV-INODE-060 (broken): The file-only flags (REALTIME, EXTSIZE; NEWRTBM only on the rt bitmap inode) are set only on regular files
- XFS-INV-INODE-068 (broken): The quota inodes named by sb_uquotino, sb_gquotino and sb_pquotino are regular files
- XFS-INV-INODE-073 (broken): The extent count in di_anextents (or di_big_anextents with large extent counts) equals the number of extent records of the attribute fork
- XFS-INV-INODE-074 (broken): The di_nblocks of an inode equals the number of blocks of its data fork, attribute fork and bmbt blocks
- XFS-INV-INODE-085 (broken): The keys of a bmbt root equal the first key (startoff) of the child block they point to, and are in increasing order
- XFS-INV-INODE-092 (broken): The data fork extents of a remote symlink are at most max_symlink_blocks in number, start at file offset 0 and are contiguous (each start offset equals the e...
- XFS-INV-INODE-096 (broken): A directory's di_size is at most XFS_DIR2_LEAF_OFFSET (32 GiB).
- XFS-INV-INODE-099 (broken): Every allocated inode whose di_nlink is 0 is on the AGI unlinked chain of bucket agino % 64 of its AG, reachable from the head agi_unlinked[agino % 64]
- XFS-INV-INODE-126 (broken): An allocated inode (di_mode non-zero) is on an AGI unlinked bucket chain exactly when its link count is zero.
- XFS-INV-INODE-128 (broken): Every inode on an AGI unlinked bucket chain is allocated and can be loaded
- XFS-INV-INV-DIR-006 (broken): A directory block's magic is the one of its kind for the superblock version: XDB3 for block directories and XDD3 for data blocks on v5, XD2B and XD2D on v4, ...
- XFS-INV-INV-DIR-009 (broken): Every unused region of a data block starts with the freetag 0xFFFF, has a length that is a multiple of 8 and stays inside the block, ends with a tag equal to...
- XFS-INV-INV-DIR-011 (broken): In a block-form directory the tail count equals the number of data entries plus tail.stale, tail.stale equals the number of leaf entries with address 0 (XFS_...
- XFS-INV-INV-DIR-013 (broken): Every leaf entry address is the dataptr (byte offset in the directory data space divided by 8) of the start of a live data entry inside the data blocks
- XFS-INV-INV-DIR-014 (broken): A directory has an entry '.' that names the directory's own inode and an entry '..' that names its parent (the root's '..' is the root); in block form both a...
- XFS-INV-INV-DIR-018 (broken): In a da node block the entries are in ascending hashval order, and each before is a dir block number inside the leaf space (XFS_DIR2_LEAF_OFFSET up to XFS_DI...
- XFS-INV-INV-DIR-020 (broken): The directory address space has three 32 GiB regions: data blocks (and the block-form block) only below XFS_DIR2_LEAF_OFFSET, leaf and da node blocks only fr...
- XFS-INV-INV-DIR-021 (broken): In a node-form directory every free block holds firstdb equal to its index among the free blocks times free_max_bests, nvalid at most free_max_bests, nused a...
- XFS-INV-INV-DIR-024 (broken): No two entries of one directory have the same name (compared byte for byte, or after ASCII case folding on an ASCII-CI directory)
- XFS-INV-INV-DIR-025 (broken): Every directory except the root is named by exactly one entry of one parent directory, and its '..' (the shortform header parent) is the inode number of that...
- XFS-INV-INV-DIR-027 (broken): On a filesystem with the ASCII-CI flag (sb_versionnum BORGBIT) the hash stored for each name in a block or leaf directory is the case-folded hash (xfs_ascii_...
- XFS-INV-INV-DIR-032 (broken): A shortform directory's di_size is at least the size of its header (6 bytes with 4-byte inumbers, 10 with 8-byte inumbers) and covers its entries
- XFS-INV-INV-DIR-052 (broken): Every live data entry of a directory has exactly one leaf entry (hashval, address) naming it, and every non-stale leaf entry names an existing data entry.
- XFS-INV-INV-DIR-056 (broken): In a directory's da tree every pointer of a da node names a block of the level below it (never the node itself or an ancestor), so a descent from the root en...
- XFS-INV-INV-DIR-067 (broken): The inumber of a directory entry (and the parent field of a shortform header) names an inode the inode btree records as allocated.
- XFS-INV-LOG-002 (broken): With SECTORBIT set sb_logsectsize equals 1<<sb_logsectlog; without it both are zero
- XFS-INV-LOG-003 (broken): sb_logblocks is at most XFS_MAX_LOG_BLOCKS and its byte size at most XFS_MAX_LOG_BYTES
- XFS-INV-LOG-004 (broken): sb_logblocks is at least the minimum xfs_log_calc_minimum_size computes from the transaction reservations
- XFS-INV-LOG-005 (broken): A record header's h_version is XLOG_VERSION_2 when the superblock has LOGV2 (always on v5) and XLOG_VERSION_1 otherwise
- XFS-INV-LOG-006 (broken): In a log with records to replay, sb_features_log_incompat on a v5 filesystem holds no bit outside XFS_SB_FEAT_INCOMPAT_LOG_ALL
- XFS-INV-LOG-008 (broken): A record header starts with h_magicno XLOG_HEADER_MAGIC_NUM 0xFEEDbabe
- XFS-INV-LOG-010 (broken): A record header's h_fs_uuid equals the filesystem's sb_uuid (the mount check also tolerates a null uuid, as IRIX wrote it)
- XFS-INV-LOG-011 (broken): A log record's h_crc is the CRC32C of the header and the record's data; 0 (not computed) is allowed on v4, and on v5 only in the unmount record of a clean lo...
- XFS-INV-LOG-014 (broken): h_num_logops of a record equals the number of op headers (12 bytes each, with their payloads) inside the record's h_len bytes of data
- XFS-INV-LOG-015 (broken): oh_clientid of every op header is XFS_TRANSACTION (0x69) or XFS_LOG (0xaa)
- XFS-INV-LOG-016 (broken): oh_len of an op header does not run past the end of the record's h_len data bytes (the payload ends inside the record)
- XFS-INV-LOG-018 (broken): The first region of a logged transaction is an xfs_trans_header whose th_magic is XFS_TRANS_HEADER_MAGIC (0x5452414e)
- XFS-INV-LOG-019 (broken): The type (first u16, ilf_type or blf_type, host byte order) of every logged item is one with a recovery handler: BUF 0x123c, INODE 0x123b, DQUOT 0x123d, QUOT...
- XFS-INV-LOG-030 (broken): An XMI log item has __pad 0, xmi_flags inside XFS_EXCHMAPS_LOGGED_FLAGS (0x1f), valid inode numbers and file extents, and non-negative sizes when SET_SIZES i...
- XFS-INV-LOG-032 (broken): The cycle numbers of the log blocks are consistent: the head cycle is the cycle of the last block or one more, and no block inside the dirty region holds cyc...
- XFS-INV-LOG-037 (broken): With the SECTOR feature, sb_logsectlog is at least 9 (BBSHIFT, 512-byte sectors)
- XFS-INV-LOG-038 (broken): With the SECTOR feature, sb_logsectlog does not exceed the data sector log (sb_sectlog)
- XFS-INV-LOG-039 (broken): An internal log lies inside one allocation group and ends at or before sb_dblocks
- XFS-INV-LOG-064 (broken): A log holding an ATTRI item with op SET, REPLACE or REMOVE belongs to a filesystem whose sb_features_log_incompat has XFS_SB_FEAT_INCOMPAT_LOG_XATTRS (bit 0)
- XFS-INV-LOG-069 (broken): A record's h_cycle, the cycle part of its h_lsn and the cycle of each extended header (xh_cycle) equal the cycle stamped in the first word of the record's da...
- XFS-INV-LOG-070 (broken): A record header's h_size is a multiple of 512 and at most XLOG_MAX_RECORD_BSIZE (262144)
- XFS-INV-LOG-075 (broken): ATTRI parent-pointer ops (PPTR_SET 4, PPTR_REMOVE 5, PPTR_REPLACE 6) occur only on a filesystem with the PARENT incompat feature (xfs_has_parent)
- XFS-INV-LOG-076 (broken): An ATTRI PPTR_SET or PPTR_REMOVE item has alfi_value_len equal to sizeof(xfs_parent_rec) (12) and alfi_name_len from 1 to 255 (XATTR_NAME_MAX); for PPTR_REPL...
- XFS-INV-LOG-080 (broken): The value region of an ATTRI parent-pointer item passes xfs_parent_valuecheck: the filesystem has parent pointers, the value is a 12-byte xfs_parent_rec, and...
- XFS-INV-LOG-082 (broken): In a BUI log item, the extent's me_flags holds only bits of XFS_BMAP_EXTENT_FLAGS (type byte 0xFF, ATTR_FORK 1<<31, UNWRITTEN 1<<30, REALTIME 1<<29), and the...
- XFS-INV-LOG-084 (broken): A BUI log item region is at least xfs_bui_log_format_sizeof(0) = 16 bytes and exactly xfs_bui_log_format_sizeof(bui_nextents) bytes, where bui_nextents is 1 ...
- XFS-INV-LOG-088 (broken): An EFD (and EFD_RT) done-item region is at least 16 bytes and exactly xfs_efd_log_format32_sizeof(efd_nextents) or xfs_efd_log_format64_sizeof(efd_nextents) ...
- XFS-INV-LOG-092 (broken): A CUD (and CUD_RT) done-item region is exactly sizeof(struct xfs_cud_log_format) = 16 bytes
- XFS-INV-LOG-093 (broken): A RUI (and RUI_RT) log item region is at least xfs_rui_log_format_sizeof(0) = 16 bytes and exactly xfs_rui_log_format_sizeof(rui_nextents) = 16 + 32 * rui_ne...
- XFS-INV-LOG-101 (broken): The first region of a logged XMD (XFS_LI_XMD) is exactly sizeof(xfs_xmd_log_format) = 16 bytes
- XFS-INV-LOG-107 (broken): A dquot log item has a second region, the logged dquot, at least sizeof(xfs_disk_dquot) (104 bytes) long
- XFS-INV-LOG-115 (broken): When recovery clears the stale blocks after the head, the head and tail agree on cycles: head_block is below the log size, a head ahead of the tail has head_...
- XFS-INV-LOG-129 (broken): In a log version 2 record whose data exceeds 32768 bytes, each extended header's xh_cycle_data holds the original first words of the data basic blocks it cov...
- XFS-INV-LOG-139 (broken): A superblock buffer item replayed from the log leaves sb_agcount at least 1 and not below the mounted sb_agcount, and sb_rgcount not below the mounted sb_rgc...
- XFS-INV-LOG-143 (broken): The superblock log geometry is in range: sb_logsunit zero or a multiple of the block size up to the record size limit, and the log sector fields consistent (...
- XFS-INV-LOG-146 (broken): In a logged buffer item every run of set bits in blf_data_map, in 128-byte chunks, ends within the buffer length of blf_len basic blocks (blf_len * 512 bytes)
- XFS-INV-LOG-148 (broken): In a parent-pointer ATTRI log item (op PPTR_SET 4, PPTR_REMOVE 5 or PPTR_REPLACE 6) alfi_igen equals the generation number di_gen of the inode alfi_ino
- XFS-INV-LOG-149 (broken): An external log device is at least sb_logblocks filesystem blocks long
- XFS-INV-LOG-153 (broken): The alfi_ino of an ATTRI log item that no ATTRD releases names an allocated inode
- XFS-INV-LOG-154 (broken): With the SECTOR feature, a filesystem with an internal log (sb_logstart non-zero) and sb_logsectlog above 9 has LOGV2BIT (0x0400) set in sb_versionnum
- XFS-INV-METADIR-004 (broken): A metadata inode's di_metatype is below XFS_METAFILE_MAX (9); 9 is the first invalid value
- XFS-INV-METADIR-029 (broken): On a metadir filesystem sb_metadirino names an inode with XFS_DIFLAG2_METADATA set (sb_rbmino, sb_rsumino and the quota inode numbers are zero on a metadir s...
- XFS-INV-METADIR-047 (broken): A directory and the inodes its entries name agree on being metadata: a regular-tree directory entry never names an inode with XFS_DIFLAG2_METADATA, and a met...
- XFS-INV-METADIR-050 (broken): sb_metadirino of a metadir filesystem names an allocated inode that is the metadata root directory (XFS_METAFILE_DIR, DIFLAG2_METADATA, a directory)
- XFS-INV-METADIR-075 (broken): On a filesystem with the METADIR feature the superblock fields sb_rbmino and sb_rsumino are zero (the realtime bitmap and summary live under /rtgroups)
- XFS-INV-METADIR-082 (broken): An inode reached as a child of a metadata directory carries XFS_DIFLAG2_METADATA in di_flags2
- XFS-INV-PPTR-001 (broken): Every parent pointer of a file names, by p_ino, a valid directory inode (xfs_verify_dir_ino), carries in p_gen that directory's di_gen, and the directory hol...
- XFS-INV-PPTR-002 (broken): A parent pointer's attribute value is a local xfs_parent_rec of exactly 12 bytes, the entry is not flagged XFS_ATTR_INCOMPLETE, and the filesystem has the PA...
- XFS-INV-PPTR-003 (broken): A file has exactly one parent pointer for each directory entry that refers to it, matching in parent inode, parent generation and name; there are neither mor...
- XFS-INV-PPTR-004 (broken): A parent pointer's name is shorter than MAXNAMELEN (256 bytes) and contains no '/' and no NUL byte
- XFS-INV-PPTR-012 (broken): A parent pointer xattr has a name that passes the directory name check and a 12-byte value whose p_ino passes xfs_verify_dir_ino; xfs_repair treats any other...
- XFS-INV-PPTR-015 (broken): A directory has exactly one parent pointer, never two; the root directory has none
- XFS-INV-QUOTA-003 (broken): sb_qflags has no bit above XFS_PQUOTA_CHKD (0x0400): bits 0x0800 to 0x8000 are undefined
- XFS-INV-QUOTA-005 (broken): Each of sb_uquotino, sb_gquotino and sb_pquotino that is not NULLFSINO names an allocated regular-file inode that is not the root inode
- XFS-INV-QUOTA-009 (broken): Every dquot slot of an allocated quota file block has d_magic 0x4451 (XFS_DQUOT_MAGIC)
- XFS-INV-QUOTA-048 (broken): In a dquot log item, qlf_blkno is the disk address of a dquot block of the quota file, qlf_len is 1 (filesystem blocks of the buffer) and qlf_boffset is the ...
- XFS-INV-REFLINK-003 (broken): A refcount btree block's header carries bb_magic R3FC (0x52334643), a bb_blkno equal to its own disk address, the filesystem uuid in bb_uuid, the AG number i...
- XFS-INV-RMAP-005 (broken): An rmapbt block has bb_magic XFS_RMAP_CRC_MAGIC ('RMB3', 0x524d4233) and a bb_crc that is the CRC32C of the block
- XFS-INV-RT-001 (broken): On a v5 filesystem with realtime groups, every realtime bitmap and summary block starts with an rt_magic equal to XFS_RTBITMAP_MAGIC (bitmap) or XFS_RTSUMMAR...
- XFS-INV-RT-006 (broken): On a filesystem with a realtime device, sb_rextents equals sb_rblocks / sb_rextsize (integer division, non-zero), sb_rextslog equals xfs_compute_rextslog(sb_...
- XFS-INV-RT-008 (broken): The realtime device named at mount (rtdev=) exists and holds at least sb_rblocks blocks, so the last rt block can be read
- XFS-INV-RT-010 (broken): On a filesystem with realtime groups, sb_rextsize is non-zero and sb_rgextents is at least XFS_MIN_RGEXTENTS (2) and at most XFS_MAX_RGBLOCKS / sb_rextsize (...
- XFS-INV-RT-014 (broken): On a non-zoned filesystem with realtime groups and a realtime section, the realtime superblock at block 0 of realtime group 0 has rsb_magicnum XFS_RTSB_MAGIC...
- XFS-INV-RT-029 (broken): The realtime summary inode (sb_rsumino) has a di_size that is a multiple of the filesystem block size and at least the derived summary size: (sb_rextslog + 1...
- XFS-INV-RT-031 (broken): A realtime bitmap or summary block carries the rtgroups header (rt_magic, rt_crc, rt_owner) only on a v5 filesystem with realtime groups
- XFS-INV-RT-037 (broken): rsb_meta_uuid of the realtime superblock equals sb_meta_uuid of the primary superblock (sb_uuid when there is no META_UUID feature)
- XFS-INV-RT-043 (broken): every block of an rtrefcount btree below the inode root carries bb_magic XFS_RTREFC_CRC_MAGIC and a bb_crc that matches the block
- XFS-INV-RT-058 (broken): Every block of an rtrmapbt starts with bb_magic XFS_RTRMAP_CRC_MAGIC (0x4d415052); such blocks exist only on a v5 filesystem with RMAPBT
- XFS-INV-SB-006 (broken): A v4 sb_versionnum has DIRV2BIT (0x2000) and EXTFLGBIT (0x1000) set
- XFS-INV-SB-010 (broken): On a v5 filesystem sb_features_log_incompat holds only bits of XFS_SB_FEAT_INCOMPAT_LOG_ALL (bit 0, LOG_XATTRS); every bit of XFS_SB_FEAT_INCOMPAT_LOG_UNKNOW...
- XFS-INV-SB-017 (broken): The primary superblock has sb_inprogress 0; mkfs.xfs sets it to 1 only while it writes the filesystem and clears it when it has finished (secondary superbloc...
- XFS-INV-SB-029 (broken): In the primary superblock with sb_inprogress 0, sb_ifree is at most sb_icount and sb_fdblocks is at most sb_dblocks
- XFS-INV-SB-031 (broken): In a v5 filesystem the sb_crc of the superblock in sector 0 of every AG k >= 1 is the CRC32C of the whole sb_sectsize sector with the crc field zeroed
- XFS-INV-SB-040 (broken): sb_rextsize * sb_blocksize lies between XFS_MIN_RTEXTSIZE (4 KiB) and XFS_MAX_RTEXTSIZE (1 GiB) on every superblock, with or without a realtime device and al...
- XFS-INV-SB-049 (broken): sb_logstart is zero exactly when the log is external
- XFS-INV-SB-058 (broken): A v5 sb_versionnum has no bits outside XFS_SB_VERSION_OKBITS
- XFS-INV-SB-059 (broken): A v5 superblock's sb_features2 has no bit outside XFS_SB_VERSION2_OKBITS | XFS_SB_VERSION2_CRCBIT
- XFS-INV-SB-065 (broken): With RTGROUPS, sb_rgextents is at least XFS_MIN_RGEXTENTS (2)
- XFS-INV-SB-069 (broken): With RTGROUPS (METADIR), sb_rgblklog equals xfs_compute_rgblklog(sb_rgextents, sb_rextsize)
- XFS-INV-SB-078 (broken): On a v4 superblock sb_bad_features2 equals sb_features2
- XFS-INV-SB-080 (broken): sb_features_incompat has NEEDSREPAIR (0x10) clear on a consistent filesystem
- XFS-INV-SB-081 (broken): Every byte of the superblock sector after the feature-dependent end of struct xfs_dsb is zero (a v5 superblock without META_UUID, METADIR or ZONED ends at th...
- XFS-INV-SB-107 (broken): sb_rootino equals the inode number mkfs computes for the root directory, sb_rbmino and sb_rsumino equal rootino+1 and rootino+2 on a classic layout, and sb_m...
- XFS-INV-SB-108 (broken): In the primary superblock of a v5 filesystem sb_features_compat is 0, as no compat feature bit is defined
- XFS-INV-SB-116 (broken): A v4 superblock without ALIGNBIT (0x0080 in sb_versionnum) has sb_inoalignmt 0
- XFS-INV-SPECIAL-002 (broken): A character device, block device, FIFO or socket inode has di_format XFS_DINODE_FMT_DEV (0), and a regular file, directory or symlink never does
- XFS-INV-SPECIAL-004 (broken): A character device, block device, FIFO or socket inode has di_size 0 and data fork di_nextents 0, and its di_nblocks equals the number of blocks of its attri...
- XFS-INV-SYMLINK-003 (broken): A symlink's data fork is in local or extents format, never btree, and a remote symlink has at most XFS_SYMLINK_MAPS (3) extents.
- XFS-INV-SYMLINK-011 (broken): On v5 a remote symlink block's sl_lsn is not ahead of the current LSN of the log.
- XFS-INV-ZONED-005 (broken): On a v5 filesystem with INCOMPAT_ZONED, sb_rextents is a multiple of sb_rgextents (every rtgroup is a full zone)
- XFS-INV-ZONED-011 (broken): In a zoned filesystem each rtgroup's used-blocks counter (di_used_blocks of its rtrmap inode) is at most the group capacity (sb_rgextents) and at most the wr...
- XFS-INV-ZONED-013 (broken): On a zoned filesystem with ZONE_GAPS clear, the zone of every rtgroup on a zoned rt block device has length and capacity equal to the realtime group size sb_...
- XFS-INV-ZONED-016 (broken): Each zone the device reports for a zoned xfs filesystem has capacity equal to sb_rgextents blocks and length equal to the rtgroup size, and is either a conve...
- XFS-INV-ZONED-020 (broken): With an internal rt section (sb_rtstart non-zero) on a zoned device, sb_rtstart places the start of every rtgroup on a zone start of the device
- XFS-INV-ZONED-023 (broken): The zoned rt device holds at least sb_rgcount zones (device size divided by zone size is at least sb_rgcount)
- XFS-INV-ZONED-029 (broken): On a zoned filesystem with an internal rt section (sb_rtstart non-zero) the rt section ends inside the data device: the device holds at least sb_rtstart + sb...
