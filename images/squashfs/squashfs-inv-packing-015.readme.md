# squashfs-inv-packing-015

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 4096-byte blocks, 6 inodes, an export table, 1 attribute list.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. SQUASHFS-INV-PACKING-015: bytes raw:5145 108060000000000000000010000100000000; bytes raw:5137 1914000000000000; set sb fragment_table_start=4294972433. the low half names another index word. The mistake it shows: keeps 32 bits of the position: the files hold the data of s. That is the strict answer. A lenient reader opens it, and gives exactly what the manifest says for one.

Break of SQUASHFS-INV-PACKING-015 (When fragments is not 0, the fragment table's index (8 bytes per metadata block of 512 entries) lies between fragment_table_start and the next table: fragment_table_start + index length does not pass the next table, and the start is below it): bytes raw:5145 108060000000000000000010000100000000; bytes raw:5137 1914000000000000; set sb fragment_table_start=4294972433. the low half names another index word.
A reader with the mistake keeps 32 bits of the position: the files hold the data of s.
On this image `positions-32` (other data) of `wrongreaders.py` differs from Linux.
