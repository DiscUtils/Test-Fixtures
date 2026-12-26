# squashfs-inv-packing-001

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, unknown_7, 131072-byte blocks, 5 inodes, 1 fragment block, an export table.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. SQUASHFS-INV-PACKING-001: set sb compression=7. The mistake it shows: no reader is named: who does not know the number tries the usual compressor, and gives the right data.

Break of SQUASHFS-INV-PACKING-001 (The superblock compression_id (offset 20, le16) is one of 1..6 (gzip, lzma, lzo, xz, lz4, zstd); ids 0 and 7 and above name no compressor and are refused. Exception: id 2 (lzma) is written by gensquashfs (SQUASHFS-COMP-006) although the Linux driver has no lzma decoder and refuses it as unsupported): set sb compression=7.
No reader is named: who does not know the number tries the usual compressor, and gives the right data.
