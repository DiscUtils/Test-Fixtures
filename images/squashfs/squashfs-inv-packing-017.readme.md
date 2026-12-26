# squashfs-inv-packing-017

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 4096-byte blocks, 6 inodes, 1 fragment block, an export table, 1 attribute list.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. SQUASHFS-INV-PACKING-017: bytes raw:5137 108060000000000000000010000100000000; set word:frag:0 word=5137. the word names another entry, further on. The mistake it shows: follows the word behind the table: the files hold the data of s. That is the strict answer. A lenient reader opens it, and gives exactly what the manifest says for one.

Break of SQUASHFS-INV-PACKING-017 (Each fragment index entry points to a metadata block of the fragment table that lies below fragment_table_start and is readable): bytes raw:5137 108060000000000000000010000100000000; set word:frag:0 word=5137. the word names another entry, further on.
A reader with the mistake follows the word behind the table: the files hold the data of s.
On this image `index-unordered` (other data) of `wrongreaders.py` differs from Linux.
