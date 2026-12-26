# squashfs-xattr-083-v4

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, zstd, 131072-byte blocks, 65 inodes, 1 fragment block, an export table, 64 attribute lists.

SQUASHFS-XATTR-083: kv blocks and id table compressed with each supported compressor (gzip, lzo, xz, lz4, zstd) [zstd].
A reader with the mistake takes every block of the attributes for stored: other bytes, or an error.
On this image `xattr-always-raw` (other data) of `wrongreaders.py` differs from Linux.
