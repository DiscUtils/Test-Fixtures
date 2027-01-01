# Causes of damage for `exfat`

Each key names one way a damaged volume comes to be, with its letter (a half-done write by a program, b a lost or stale write, d two copies that differ, e a form a program writes though the specification forbids it). The write model: a writer changes the main structure first and the copy or the checksum after; what it did not reach is the `not_written` of the case.

| Key | Kind | Cause | Written | Not written | Source |
|---|---|---|---|---|---|
| `bitmap-stale-sector` | b | A cluster is allocated and its bitmap sector is not written | the new cluster in the FAT and the entry set | the bit in the allocation bitmap | linux v7.3 fs/exfat/balloc.c:179 exfat_set_bitmap |
| `boot-copy-differs` | d | The main boot region is changed and the backup region is not | main boot sector (root cluster) | checksum sector 11, backup region | exfat-spec 3.1 (boot region and backup) |
| `boot-sector-zeroed` | d | The main boot sector is lost while the backup region is whole | backup region | main boot sector | exfat-spec 3.1 |
| `boot-backup-zeroed` | b | The backup boot sector is lost while the main region is whole | main boot region | backup checksum sector 23 | exfat-spec 3.1 |
| `chain-link-missing` | a | A cluster is allocated and the FAT link to it is not written | DataLength, bitmap bit, end mark of cluster 8 | FatEntry[6] -> 8 | linux v7.3 fs/exfat/fatent.c:421 exfat_alloc_cluster |
| `fat-entry-bad-mark` | b | A FAT entry holds the bad-cluster mark in the middle of a chain | FAT entry 6 | the rest of the chain | exfat-spec 4.1.3 |
| `rename-dir-half` | a | A rename into a new place is cut after the new set is written | the new entry set | the removal of the old one | linux v7.3 fs/exfat/namei.c:1089 exfat_move_file |
| `entries-unused-before-live` | e | Unused entries stand before a live set in a directory | the live set | the removal of the unused entries | exfatprogs 1.4.5 tests/unused-dentries (checker test), fsck/fsck.c:1454 ER_DE_UNUSED |
| `delete-half-done` | a | A delete is cut after the File entry is cleared | InUse of the File entry | InUse of the four secondary entries | linux v7.3 fs/exfat/dir.c:541 exfat_remove_entries |
| `label-15-chars` | e | A tool writes a label of 15 characters | CharacterCount 15 | the limit of 11 characters | exfat v1.4.0 mkfs/main.c:134 setup_volume_label |
| `rename-over-half` | a | A rename over an existing name is cut after the new set is written | the new entry set | the removal of the old set of a.bin | linux v7.3 fs/exfat/namei.c:1003 exfat_rename_file |
| `image-cut` | c | A copy of the volume ends early (a cut-off image file or a short device) | every sector before the cut, among them both boot regions, the FAT, the bitmap and the root directory | every sector behind the cut, with the clusters of the files and folders that lie there | any format (case-rules B c); exfat v1.4.0 libexfat/mount.c:273 exfat_mount ("file system in sectors is larger than device") |
