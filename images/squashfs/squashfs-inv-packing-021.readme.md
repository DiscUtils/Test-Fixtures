# squashfs-inv-packing-021

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 4096-byte blocks, 14 inodes, 12 fragment blocks, an export table.

Break of SQUASHFS-INV-PACKING-021 (A metadata block decompresses to at most 8192 bytes): bytes raw:42163 78daedc7310d004008c04070f012508b6ef24101fb7569ae3ab617f957cccccccccccccccccccccccccccccccc470f43c573c8; set meta:frag:0 header=51. a stream of 8320 bytes, not a stored length.
A reader with the mistake takes all that the stream gives: every file holds the data of s.
On this image `metadata-any-length` (other data) of `wrongreaders.py` differs from Linux.
