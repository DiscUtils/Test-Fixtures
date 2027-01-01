# squashfs-val-owner-008

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 5 inodes, 1 fragment block, an export table.

SQUASHFS-VAL-OWNER-008: raw owner ids 65534, 65535, 65536 and 4294967295 stored in the id table (16-bit boundary, uid_t maximum).
A reader with the mistake keeps 16 bits of an id, or takes it for signed: another owner.
On this image `ids-16` (other data) and `ids-signed` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
