# squashfs-inv-packing-007

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, lz4, 131072-byte blocks, 5 inodes, 1 fragment block, an export table.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. SQUASHFS-INV-PACKING-007: bytes raw:98 02. The mistake it shows: opens the volume with other names, sizes or bytes, or with only a part of the files. There is only one form of lz4 blocks: a reader that passes over the version and gives the true files is the lenient one. That is the strict answer. A lenient reader opens it, and gives exactly what the manifest says for one.

Break of SQUASHFS-INV-PACKING-007 (The lz4 compressor options version field (le32 at payload offset 0) equals 1 (LZ4_LEGACY)): bytes raw:98 02.
No reader is named: there is only one form of lz4 blocks: who passes over the version gives the right data.
