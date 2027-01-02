# NTFS fixture plan

96 images built for 176 cases; 0 cases without an image. The rows are in `fixture-plan.tsv` (one per case and image); the writer of each case is in `routes.tsv`, and what no image holds is in `not-covered.md`.

## Images and their cases

| Image | Cases |
|---|---|
| `ntfs-chk-attr-004` | NTFS-CHK-ATTR-004 |
| `ntfs-chk-boot-009` | NTFS-CHK-BOOT-009 |
| `ntfs-chk-compress-011` | NTFS-CHK-COMPRESS-011 |
| `ntfs-chk-wof-006` | NTFS-CHK-WOF-006 |
| `ntfs-dmg-attrlist-013` | NTFS-DMG-ATTRLIST-013 |
| `ntfs-dmg-boot-007` | NTFS-DMG-BOOT-007 |
| `ntfs-dmg-boot-008` | NTFS-DMG-BOOT-008 |
| `ntfs-dmg-index-013` | NTFS-DMG-INDEX-013 |
| `ntfs-dmg-mft-006` | NTFS-DMG-MFT-006 |
| `ntfs-dmg-mft-008` | NTFS-DMG-MFT-008 |
| `ntfs-dmg-mft-010` | NTFS-DMG-MFT-010 |
| `ntfs-dmg-record-010` | NTFS-DMG-RECORD-010 |
| `ntfs-dmg-record-014` | NTFS-DMG-RECORD-014 |
| `ntfs-dmg-record-021` | NTFS-DMG-RECORD-021 |
| `ntfs-dmg-record-023` | NTFS-DMG-RECORD-023 |
| `ntfs-dmg-reparse-015` | NTFS-DMG-REPARSE-015 |
| `ntfs-grd-boot-005` | NTFS-GRD-BOOT-005 |
| `ntfs-grd-boot-006` | NTFS-GRD-BOOT-006 |
| `ntfs-grd-name-018` | NTFS-GRD-NAME-018 |
| `ntfs-grd-wof-007` | NTFS-GRD-WOF-007 |
| `ntfs-val-attrlist-009` | NTFS-VAL-ATTRLIST-009 |
| `ntfs-val-attrlist-012` | NTFS-VAL-ATTRLIST-012 |
| `ntfs-val-boot-001` | NTFS-VAL-BOOT-001 |
| `ntfs-val-boot-012` | NTFS-VAL-BOOT-012 |
| `ntfs-val-compress-005` | NTFS-VAL-COMPRESS-005 |
| `ntfs-val-compress-006` | NTFS-VAL-COMPRESS-006 |
| `ntfs-val-data-004` | NTFS-VAL-DATA-004 |
| `ntfs-val-data-008` | NTFS-VAL-DATA-008 |
| `ntfs-val-data-011` | NTFS-VAL-DATA-011 |
| `ntfs-val-data-014` | NTFS-VAL-DATA-014 |
| `ntfs-val-data-020` | NTFS-VAL-DATA-020 |
| `ntfs-val-data-023` | NTFS-VAL-DATA-023 |
| `ntfs-val-data-024` | NTFS-VAL-DATA-024 |
| `ntfs-val-ea-004` | NTFS-VAL-EA-004 |
| `ntfs-val-index-003` | NTFS-VAL-INDEX-003 |
| `ntfs-val-index-004` | NTFS-VAL-INDEX-004 |
| `ntfs-val-index-005` | NTFS-VAL-INDEX-005 |
| `ntfs-val-index-008` | NTFS-VAL-INDEX-008 |
| `ntfs-val-index-009` | NTFS-VAL-INDEX-009 |
| `ntfs-val-info-003` | NTFS-VAL-INFO-003 |
| `ntfs-val-info-004` | NTFS-VAL-INFO-004 |
| `ntfs-val-lnx-base` | NTFS-VAL-ATTR-001, NTFS-VAL-DATA-002, NTFS-VAL-INFO-001, NTFS-VAL-NAME-008, NTFS-VAL-NAME-012 |
| `ntfs-val-lnx-compressed` | NTFS-VAL-COMPRESS-001, NTFS-VAL-COMPRESS-003 |
| `ntfs-val-lnx-compressed-runs` | NTFS-VAL-COMPRESS-003 |
| `ntfs-val-lnx-ea` | NTFS-VAL-EA-001, NTFS-VAL-EA-003 |
| `ntfs-val-lnx-names` | NTFS-VAL-NAME-002, NTFS-VAL-NAME-005, NTFS-VAL-NAME-006 |
| `ntfs-val-lnx-reparse` | NTFS-VAL-REPARSE-001, NTFS-VAL-REPARSE-002, NTFS-VAL-REPARSE-004, NTFS-VAL-REPARSE-005, NTFS-VAL-REPARSE-006, NTFS-VAL-REPARSE-008 |
| `ntfs-val-lnx-runs` | NTFS-VAL-DATA-002 |
| `ntfs-val-lnx-security` | NTFS-VAL-SECURITY-001, NTFS-VAL-SECURITY-002 |
| `ntfs-val-lnx-special` | NTFS-VAL-EA-005, NTFS-VAL-EA-006, NTFS-VAL-RECORD-019 |
| `ntfs-val-log-001` | NTFS-VAL-LOG-001 |
| `ntfs-val-log-002` | NTFS-VAL-LOG-002 |
| `ntfs-val-log-004` | NTFS-VAL-LOG-004 |
| `ntfs-val-log-006` | NTFS-VAL-LOG-006 |
| `ntfs-val-log-009` | NTFS-VAL-LOG-009 |
| `ntfs-val-mft-001` | NTFS-VAL-MFT-001 |
| `ntfs-val-mft-002` | NTFS-VAL-MFT-002 |
| `ntfs-val-mft-003` | NTFS-VAL-MFT-003 |
| `ntfs-val-mft-004` | NTFS-VAL-MFT-004 |
| `ntfs-val-name-020` | NTFS-VAL-NAME-020 |
| `ntfs-val-nt4-base` | NTFS-VAL-INFO-001, NTFS-VAL-MFT-005, NTFS-VAL-MFT-007, NTFS-VAL-RECORD-003, NTFS-VAL-VOLUME-005 |
| `ntfs-val-nt4-compressed` | NTFS-VAL-COMPRESS-001 |
| `ntfs-val-nt4-converted` | NTFS-VAL-BOOT-010, NTFS-VAL-DATA-026, NTFS-VAL-MFT-014 |
| `ntfs-val-record-004` | NTFS-VAL-RECORD-004 |
| `ntfs-val-record-005` | NTFS-VAL-RECORD-005 |
| `ntfs-val-record-016` | NTFS-VAL-RECORD-016 |
| `ntfs-val-record-020` | NTFS-VAL-RECORD-020 |
| `ntfs-val-reparse-010` | NTFS-VAL-REPARSE-010 |
| `ntfs-val-reparse-012` | NTFS-VAL-REPARSE-012 |
| `ntfs-val-security-011` | NTFS-VAL-SECURITY-011 |
| `ntfs-val-srv-attrlist` | NTFS-VAL-ATTRLIST-001, NTFS-VAL-ATTRLIST-002, NTFS-VAL-ATTRLIST-005, NTFS-VAL-ATTRLIST-006 |
| `ntfs-val-srv-attrlist-split` | NTFS-VAL-ATTRLIST-003, NTFS-VAL-ATTRLIST-004 |
| `ntfs-val-srv-base` | NTFS-VAL-ATTR-001, NTFS-VAL-ATTR-005, NTFS-VAL-BOOT-004, NTFS-VAL-DATA-001, NTFS-VAL-DATA-002, NTFS-VAL-DATA-003, NTFS-VAL-DATA-005, NTFS-VAL-DATA-006, NTFS-VAL-DATA-007, NTFS-VAL-DATA-009, NTFS-VAL-DATA-010, NTFS-VAL-INDEX-007, NTFS-VAL-INFO-002, NTFS-VAL-INFO-005, NTFS-VAL-LOG-003, NTFS-VAL-NAME-009, NTFS-VAL-RECORD-001, NTFS-VAL-RECORD-006, NTFS-VAL-RECORD-007, NTFS-VAL-RECORD-008, NTFS-VAL-RECORD-009 |
| `ntfs-val-srv-cluster-8k` | NTFS-VAL-BOOT-003, NTFS-VAL-INDEX-002 |
| `ntfs-val-srv-compressed` | NTFS-VAL-COMPRESS-002, NTFS-VAL-COMPRESS-004, NTFS-VAL-COMPRESS-007, NTFS-VAL-COMPRESS-008, NTFS-VAL-COMPRESS-009, NTFS-VAL-COMPRESS-010 |
| `ntfs-val-srv-encrypted` | NTFS-VAL-ATTR-002, NTFS-VAL-DATA-012, NTFS-VAL-DATA-013 |
| `ntfs-val-srv-fragmented` | NTFS-VAL-ATTRLIST-010, NTFS-VAL-ATTRLIST-011 |
| `ntfs-val-srv-index` | NTFS-VAL-INDEX-001, NTFS-VAL-INDEX-006 |
| `ntfs-val-srv-large-records` | NTFS-VAL-RECORD-017 |
| `ntfs-val-srv-more` | NTFS-VAL-COMPRESS-012, NTFS-VAL-COMPRESS-013, NTFS-VAL-DATA-027, NTFS-VAL-REPARSE-011, NTFS-VAL-REPARSE-013, NTFS-VAL-REPARSE-014 |
| `ntfs-val-srv-names` | NTFS-VAL-NAME-001, NTFS-VAL-NAME-003, NTFS-VAL-NAME-004, NTFS-VAL-NAME-007, NTFS-VAL-NAME-010, NTFS-VAL-NAME-011 |
| `ntfs-val-srv-ordinary` | NTFS-VAL-ATTR-009, NTFS-VAL-BOOT-011, NTFS-VAL-DATA-021, NTFS-VAL-DATA-022, NTFS-VAL-DATA-025, NTFS-VAL-DATA-028, NTFS-VAL-MFT-011, NTFS-VAL-MFT-012, NTFS-VAL-NAME-019, NTFS-VAL-NAME-021, NTFS-VAL-NAME-022, NTFS-VAL-RECORD-015, NTFS-VAL-RECORD-018 |
| `ntfs-val-srv-reparse` | NTFS-VAL-EA-002, NTFS-VAL-REPARSE-003, NTFS-VAL-REPARSE-007 |
| `ntfs-val-srv-sector4k` | NTFS-VAL-BOOT-002, NTFS-VAL-RECORD-002 |
| `ntfs-val-srv-security` | NTFS-VAL-SECURITY-005 |
| `ntfs-val-srv-security-large` | NTFS-VAL-SECURITY-003, NTFS-VAL-SECURITY-004 |
| `ntfs-val-srv-security-many` | NTFS-VAL-SECURITY-009, NTFS-VAL-SECURITY-010, NTFS-VAL-SECURITY-012 |
| `ntfs-val-srv-wof` | NTFS-VAL-WOF-001, NTFS-VAL-WOF-002, NTFS-VAL-WOF-003, NTFS-VAL-WOF-004 |
| `ntfs-val-volume-001` | NTFS-VAL-VOLUME-001 |
| `ntfs-val-volume-002` | NTFS-VAL-VOLUME-002 |
| `ntfs-val-volume-003` | NTFS-VAL-VOLUME-003 |
| `ntfs-val-volume-004` | NTFS-VAL-VOLUME-004 |
| `ntfs-val-volume-007` | NTFS-VAL-VOLUME-007 |
| `ntfs-val-w2k-base` | NTFS-VAL-RECORD-003, NTFS-VAL-VOLUME-005 |
| `ntfs-val-w2k-index-split` | NTFS-VAL-INDEX-016 |
| `ntfs-val-wof-005` | NTFS-VAL-WOF-005 |

## Rules of the plan

- Slug: `ntfs-<class>-<writer or area>-<topic>`; a field edit of a base is `ntfs-<class>-<area>-<number>` and has the name of its case (`ntfs-grd-data-017`).
- A case has one home image; a further row is a second form of it (1.2 and 3.0 volumes, 512-byte clusters) or the same object on an edit base.
- An image is never overwritten or renamed: a rebuild is a new case with the next number of its area, and the old case is removed in `candidates.tsv`.
- Not built: forms that need the Windows server's view, which this round did not use (`not-covered.md`, state `cannot-build`).
