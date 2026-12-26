# squashfs-inv-volume-018

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 2097152-byte blocks, 2 inodes, an export table.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. SQUASHFS-INV-VOLUME-018: set sb block_size=2097152 block_log=21. The mistake it shows: counts in blocks of 2 MiB: the second block's data is where the third's should be, which is lost. That is the strict answer. A lenient reader opens it, and gives exactly what the manifest says for one.

Break of SQUASHFS-INV-VOLUME-018 (block_size is at most SQUASHFS_FILE_MAX_SIZE (1 MiB) and block_log is at most SQUASHFS_FILE_MAX_LOG (20)): set sb block_size=2097152 block_log=21.
A reader with the mistake counts in blocks of 2 MiB: the second block's data is where the third's should be, which is lost.
On this image `block-size-any` (other data) of `wrongreaders.py` differs from Linux.
