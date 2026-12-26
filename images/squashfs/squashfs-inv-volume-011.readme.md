# squashfs-inv-volume-011

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 2061 inodes, an export table.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. SQUASHFS-INV-VOLUME-011: set word:id:1 word=pos:meta:id:0. the word is the first one again, not 0: a position that holds ids. The mistake it shows: follows the second word to the first block again: the last files belong to the first owners. That is the strict answer. A lenient reader opens it, and gives exactly what the manifest says for one.

Break of SQUASHFS-INV-VOLUME-011 (The id index words are strictly increasing and each step is at most 8194 bytes): set word:id:1 word=pos:meta:id:0. the word is the first one again, not 0: a position that holds ids.
A reader with the mistake follows the second word to the first block again: the last files belong to the first owners.
On this image `index-unordered` (other data) of `wrongreaders.py` differs from Linux.
