# squashfs-inv-xattr-001

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 5 inodes, 1 fragment block, an export table, 0 attribute lists.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. SQUASHFS-INV-XATTR-001: set xhdr xattr_ids=0. The mistake it shows: gives the files without their attributes. That is the strict answer. A lenient reader opens it, and gives exactly what the manifest says for one.

Break of SQUASHFS-INV-XATTR-001 (xattr_ids in the xattr id table header is at least 1 whenever an xattr id table is present): set xhdr xattr_ids=0.
A reader with the mistake gives the files without their attributes.
On this image `none-is-none` (other data) of `wrongreaders.py` differs from Linux.
