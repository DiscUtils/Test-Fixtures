# squashfs-inv-packing-015-b1

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 4096-byte blocks, 3 inodes, an export table.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. SQUASHFS-INV-PACKING-015: set sb fragment_table_start=0xffffffffffffffff. the value that says `no table` in the other fields; the number of fragments stays 1. The mistake it shows: takes the value for `no fragment table`: f lacks its tail. That is the strict answer. A lenient reader opens it, and gives exactly what the manifest says for one.

Break of SQUASHFS-INV-PACKING-015 (When fragments is not 0, the fragment table's index (8 bytes per metadata block of 512 entries) lies between fragment_table_start and the next table: fragment_table_start + index length does not pass the next table, and the start is below it): set sb fragment_table_start=0xffffffffffffffff. the value that says `no table` in the other fields; the number of fragments stays 1.
A reader with the mistake takes the value for `no fragment table`: f lacks its tail.
On this image `sentinel-is-no-fragments` (other data) of `wrongreaders.py` differs from Linux.
