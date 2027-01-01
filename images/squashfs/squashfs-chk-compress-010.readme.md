# squashfs-chk-compress-010

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, lz4, 131072-byte blocks, 5 inodes, 1 fragment block, an export table.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. SQUASHFS-CHK-COMPRESS-010: bytes raw:98 02. The mistake it shows: A reader that meets the unknown lz4 version opens the volume without an error but shows no files or only a part of them, instead of refusing it or giving /f, /g, /p and /q whole. That is the strict answer. A lenient reader opens it, and gives exactly what the manifest says for one.

Break of SQUASHFS-CHK-COMPRESS-010 (The lz4 compressor options version field (le32 at payload offset 0) equals 1 (LZ4_LEGACY)): bytes raw:98 02.
A reader with the mistake does not look at the version of the lz4 options: opens the volume.
On this image `options-version-ignored` (opens what has to be refused) of `wrongreaders.py` differs from Linux.
