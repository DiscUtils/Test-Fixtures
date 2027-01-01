# Causes of damage in `partitions`

One row per state that a known cause leaves; a record's `cause.key` names it, and `kind` is the letter of case-rules B. The state is what is on the disk after it: whole sectors,
with the CRCs of the structures around them as they were.

| Key | Kind | Cause | Written | Not written | Source |
|---|---|---|---|---|---|
| `apm-count-copy-differs` | d | one map entry's copy of the map's entry count is changed and the others are not | pmMapBlkCnt of entry 2 | the counts of the other entries | inside-macintosh-devices:scsi-manager.txt:603 pmMapBlkCnt |
| `gpt-backup-before-primary` | a | an update of a GPT disk is interrupted: the backup is updated before the primary | the backup header and array | the primary array and header | uefi-spec:uefi-2.11.txt:12742 5.3.2 |
| `gpt-primary-header-lost` | b | the sector of the primary GPT header is lost or zeroed | the backup header and both arrays | the primary header | uefi-spec:uefi-2.11.txt:12748 5.3.2 (the backup is used when the primary is invalid) |
| `gpt-primary-array-lost` | b | sectors of the primary entry array are overwritten | the primary header, the backup header and the backup array | the entries of the primary array | uefi-spec:uefi-2.11.txt:12748 5.3.2 (the backup is used when the primary is invalid) |
| `gpt-headers-lost` | b | both GPT header sectors are lost or zeroed | both arrays | both headers | uefi-spec:uefi-2.11.txt:12751 5.3.2 (both copies corrupt: no valid GPT) |
| `image-cut-behind-last-usable` | c | a copy of the disk ended early, behind the last usable LBA | everything before the cut | the backup array and the backup header | uefi-spec:uefi-2.11.txt:12727 5.3.2 (the AlternateLBA is checked) |
| `gpt-disk-copied-to-smaller` | c | a disk is copied to a smaller one | everything before the end of the smaller disk, the primary header and array with their right CRCs | what lay behind it: the end of a partition, the backup array and the backup header | uefi-spec:uefi-2.11.txt:12727 5.3.2 (the AlternateLBA is checked) |
| `mbr-disk-copied-to-smaller` | c | a disk is copied to a smaller one | everything before the end of the smaller disk, the MBR as it was | what lay behind it: a whole partition | linux:block/partitions/core.c:541 blk_add_partition (a start past the end is met and left out) |
| `mbr-isohybrid-nested` | e | xorriso writes an isohybrid MBR: entry 1 from LBA 0 over the whole image with a type other than 0x00, entry 2 (0xEF) over the EFI image inside it | both entries | nothing | libisofs:libisofs/system_area.c:2182-2192 iso_write_system_area; libisofs:libisofs/make_isohybrid_mbr.c:572-608 |
