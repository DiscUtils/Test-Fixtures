# squashfs-inv-volume-014

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 4096-byte blocks, 3 inodes, 1 fragment block, an export table, 1 attribute list.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. SQUASHFS-INV-VOLUME-014: set inode:/ uid=5. the index is a few above the count. The mistake it shows: reads on behind the id table: the root's owner is a number made of an attribute's name. That is the strict answer. A lenient reader opens it, and gives exactly what the manifest says for one.

Break of SQUASHFS-INV-VOLUME-014 (Each inode uid and gid index is below no_ids): set inode:/ uid=5. the index is a few above the count.
A reader with the mistake reads on behind the id table: the root's owner is a number made of an attribute's name.
On this image `carries-on-anywhere` (other data) of `wrongreaders.py` differs from Linux.
