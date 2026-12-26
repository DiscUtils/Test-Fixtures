# squashfs-inv-volume-012

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 5 inodes, 1 fragment block, an export table, 1 attribute list.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. SQUASHFS-INV-VOLUME-012: bytes raw:996 0c80591b00005a1b00005b1b0000; set word:id:0 word=996. the word names other numbers, further on. The mistake it shows: follows the word behind the table: the files have other owners. That is the strict answer. A lenient reader opens it, and gives exactly what the manifest says for one.

Break of SQUASHFS-INV-VOLUME-012 (The last id index word is below id_table_start and within 8194 bytes of it): bytes raw:996 0c80591b00005a1b00005b1b0000; set word:id:0 word=996. the word names other numbers, further on.
A reader with the mistake follows the word behind the table: the files have other owners.
On this image `index-unordered` (other data) of `wrongreaders.py` differs from Linux.
