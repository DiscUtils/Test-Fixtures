# squashfs-inv-volume-016

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 1101 inodes, an export table.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. SQUASHFS-INV-VOLUME-016: set word:export:1 word=pos:meta:export:0. the word is the first one again, not 0. The mistake it shows: follows the second word to the first block again: the handles from 1025 on open the first files. Handles are not compared: a reader that opens the volume and gives the true files by path is the lenient one. That is the strict answer. A lenient reader opens it, and gives exactly what the manifest says for one.

Break of SQUASHFS-INV-VOLUME-016 (The lookup index words are strictly increasing and each step is at most 8194 bytes): set word:export:1 word=pos:meta:export:0. the word is the first one again, not 0.
A reader with the mistake follows the second word to the first block again: the handles from 1025 on open the first files.
On this image `index-unordered` (other data) of `wrongreaders.py` differs from Linux.
