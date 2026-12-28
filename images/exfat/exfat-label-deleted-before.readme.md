# exfat-label-deleted-before

**Facts** (generated from the build log and the tally): a 16 MiB image.

A deleted label entry with its old name ahead of the live one, and a deleted volume GUID. What a careless reader does with it: matches on TypeCode and ignores InUse, so it reports the old label or GUID. On the default route a careless reader reports the old GUID; on the field-edit route of the mkfs.exfat base, where the deleted label is ahead of the live one, it reports OLDNAME and the GUID. On the mkexfatfs base the deleted entry has no name and is ahead of the live label, so a careless reader reports no label instead of NEWNAME (without the live label it would give the same empty label as a right reader). Linux skips 03h and 20h (linux-exfat-reader-system.md:81-103); fsck.exfat passes them without a message. relan exfatlabel clearing a label also writes 03h. A 20h slot of zeros is what mkfs.exfat without -U reserves. No writer leaves a deleted label that still holds a name.
