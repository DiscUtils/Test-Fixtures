# squashfs-inv-volume-023-b2

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 5 inodes, 1 fragment block, an export table, 1 attribute list.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. SQUASHFS-INV-VOLUME-023: bytes raw:996 0c80591b00005a1b00005b1b0000; bytes raw:4367 e403000000000000; set sb id_table_start=4367. another index word is at the place that is named. The mistake it shows: reads the index from behind the volume: the files have other owners. That is the strict answer. A lenient reader opens it, and gives exactly what the manifest says for one.

Break of SQUASHFS-INV-VOLUME-023 (table starts are inside bytes_used and ordered: inode table < directory table <= fragment table < export table < id table, each optional table counted only when present (the xattr id table, when present, after the id table's data); each table ends where the next begins): bytes raw:996 0c80591b00005a1b00005b1b0000; bytes raw:4367 e403000000000000; set sb id_table_start=4367. another index word is at the place that is named.
A reader with the mistake reads the index from behind the volume: the files have other owners.
On this image `used-ignored` (other data) of `wrongreaders.py` differs from Linux.
