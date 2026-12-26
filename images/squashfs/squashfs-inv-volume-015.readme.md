# squashfs-inv-volume-015

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 5 inodes, 1 fragment block, an export table, 1 attribute list.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. SQUASHFS-INV-VOLUME-015: bytes raw:996 288020000000000000000000000000000000400000000000000078000000000000009800000000000000; bytes raw:988 e403000000000000; set sb lookup_table_start=988. another index word is at the place that is named. The mistake it shows: opens g by the handle of f, and f by that of g. Handles are not compared: a reader that opens the volume and gives the true files by path is the lenient one. That is the strict answer. A lenient reader opens it, and gives exactly what the manifest says for one.

Break of SQUASHFS-INV-VOLUME-015 (The lookup index array length implied by inodes (ceil(inodes*8/8192) words of 8 bytes) equals next_table - lookup_table_start): bytes raw:996 288020000000000000000000000000000000400000000000000078000000000000009800000000000000; bytes raw:988 e403000000000000; set sb lookup_table_start=988. another index word is at the place that is named.
A reader with the mistake opens g by the handle of f, and f by that of g.
On this image `index-unordered` (other data) of `wrongreaders.py` differs from Linux.
