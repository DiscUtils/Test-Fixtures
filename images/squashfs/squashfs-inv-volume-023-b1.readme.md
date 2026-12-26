# squashfs-inv-volume-023-b1

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 4096-byte blocks, 6 inodes, 1 fragment block, an export table, 1 attribute list.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. SQUASHFS-INV-VOLUME-023: bytes raw:5145 108060000000000000000010000100000000; bytes raw:5137 1914000000000000; set sb fragment_table_start=5137. another index word is at the place that is named. The mistake it shows: reads the index behind the other tables: the files hold the data of s. That is the strict answer. A lenient reader opens it, and gives exactly what the manifest says for one.

Break of SQUASHFS-INV-VOLUME-023 (table starts are inside bytes_used and ordered: inode table < directory table <= fragment table < export table < id table, each optional table counted only when present (the xattr id table, when present, after the id table's data); each table ends where the next begins): bytes raw:5145 108060000000000000000010000100000000; bytes raw:5137 1914000000000000; set sb fragment_table_start=5137. another index word is at the place that is named.
A reader with the mistake reads the index behind the other tables: the files hold the data of s.
On this image `index-unordered` (other data) of `wrongreaders.py` differs from Linux.
