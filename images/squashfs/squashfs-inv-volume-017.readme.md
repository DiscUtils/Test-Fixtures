# squashfs-inv-volume-017

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 5 inodes, 1 fragment block, an export table, 1 attribute list.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. SQUASHFS-INV-VOLUME-017: bytes raw:988 288020000000000000000000000000000000400000000000000078000000000000009800000000000000; set word:export:0 word=988. the word names another table, further on. The mistake it shows: follows the word behind the table: opens g by the handle of f, and f by that of g. Handles are not compared: a reader that opens the volume and gives the true files by path is the lenient one. That is the strict answer. A lenient reader opens it, and gives exactly what the manifest says for one.

Break of SQUASHFS-INV-VOLUME-017 (The last lookup index word is below lookup_table_start and within 8194 bytes of it): bytes raw:988 288020000000000000000000000000000000400000000000000078000000000000009800000000000000; set word:export:0 word=988. the word names another table, further on.
A reader with the mistake follows the word behind the table: opens g by the handle of f, and f by that of g.
On this image `index-unordered` (other data) of `wrongreaders.py` differs from Linux.
