# Causes of damage in `reiserfs`

One row per state that a known cause leaves; a record's `cause.key` names it, and `kind` is the letter of case-rules B. The format has no checksum on any block, so nothing but the structure shows the damage.
What the log covers is whole or absent after a replay; states that the format recovers itself (unreplayed log, missing commit block, safe links) are valid and not listed.

| Key | Kind | Cause | Written | Not written | Source |
|---|---|---|---|---|---|
| `lost-leaf` | b | a bad sector, or a write that the disk dropped, in a leaf | the parent's pointer and delimiting key | the leaf: zeros or an older block | any format; remedy `reiserfsck --rebuild-tree` (reiserfsprogs:fsck/pass0.c) |
| `lost-super` | b | the superblock's sector is lost | everything else, a copy of the superblock in the log among it | the superblock: zeros | any format; remedy `reiserfsck --rebuild-sb` (reiserfsprogs:fsck/super.c) |
| `lost-journal-header` | b | the sector of the journal header reads as zeros, since it was discarded or lost | the log with its transactions | the header: zeros | any format; the driver then scans the log (linux:fs/reiserfs/journal.c journal_read) |
| `journal-device-lost` | b | the disk with the log is gone | the main volume | the log with its last transactions | reiserfsprogs:tune/reiserfstune.8.in `--no-journal-available` |
| `journal-device-other` | b | the log device belongs to another volume, or was formatted again | the main volume with its own journal magic | the matching journal header | linux:fs/reiserfs/journal.c journal_init (sh-460) |
| `image-cut` | c | a copy ended early | everything before the cut | everything behind it | any format; linux:fs/reiserfs/super.c reiserfs_fill_super compares the sizes |
| `rebuild-tree-interrupted` | a | `reiserfsck --rebuild-tree` stopped after its first write | a superblock without a root | the new tree | reiserfsprogs:fsck/pass0.c, fsck/main.c; linux:fs/reiserfs/super.c read_super_block (super-6519) |
