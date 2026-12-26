# squashfs-inv-xattr-003

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 521 inodes, an export table, 520 attribute lists.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. SQUASHFS-INV-XATTR-003: set word:xattr:1 word=pos:meta:xattr:0. the word is the first one again, not 0. The mistake it shows: follows the second word to the first block again: the last files have the attributes of the first. That is the strict answer. A lenient reader opens it, and gives exactly what the manifest says for one.

Break of SQUASHFS-INV-XATTR-003 (Consecutive xattr id index entries are strictly ascending and at most SQUASHFS_METADATA_SIZE + 2 bytes apart): set word:xattr:1 word=pos:meta:xattr:0. the word is the first one again, not 0.
A reader with the mistake follows the second word to the first block again: the last files have the attributes of the first.
On this image `index-unordered` (other data) of `wrongreaders.py` differs from Linux.
