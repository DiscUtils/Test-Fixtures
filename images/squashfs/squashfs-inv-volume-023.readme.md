# squashfs-inv-volume-023

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 5 inodes, 1 fragment block, an export table, 1 attribute list.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. SQUASHFS-INV-VOLUME-023: bytes raw:988 30800300000000000000020000002000000002000000660000ffff0200000067400001000200000070780002000200000071; set sb directory_table_start=4294968284. the start is above 4 GiB, not that of the inode table; the low half names another listing. The mistake it shows: keeps 32 bits of the position: f is g, and g is f. That is the strict answer. A lenient reader opens it, and gives exactly what the manifest says for one.

Break of SQUASHFS-INV-VOLUME-023 (table starts are inside bytes_used and ordered: inode table < directory table <= fragment table < export table < id table, each optional table counted only when present (the xattr id table, when present, after the id table's data); each table ends where the next begins): bytes raw:988 30800300000000000000020000002000000002000000660000ffff0200000067400001000200000070780002000200000071; set sb directory_table_start=4294968284. the start is above 4 GiB, not that of the inode table; the low half names another listing.
A reader with the mistake keeps 32 bits of the position: f is g, and g is f.
On this image `positions-32` (other data) of `wrongreaders.py` differs from Linux.
