# squashfs-sb-001

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 5 inodes, 1 fragment block, an export table.

SQUASHFS-SB-001: magic 0x73717368 ('hsqs') at offset 0, little-endian: the only value the kernel accepts; SQUASHFS-SB-002: version 4.0 (s_major=4, s_minor=0): the pair every writer writes; SQUASHFS-SB-011: flags bit 6 (DUPLICATE, mask 64) set: duplicate-file detection flag (kernel/tools name DUPLICATE, tools-ng NO_DUPLICATES: check whether set means checked or not checked in each writer); SQUASHFS-SB-027: bytes_used less than the file size (padding to 4096 after the image by mksquashfs, or image embedded in a larger file); SQUASHFS-SB-036: Typical image from mksquashfs: 96-byte superblock at offset 0, magic 0x73717368, version 4.0, block_size 131072 with block_log 17, default flags (duplicate and exportable bits set), tables in order inode, directory, fragment, lookup, id, bytes_used equals the length before 4096 padding; SQUASHFS-SB-049: Superblock compression field holds each compressor id the writers produce: 1 gzip, 3 lzo, 4 xz, 5 lz4, 6 zstd (and 2 lzma, SQUASHFS-COMP-006).
SQUASHFS-SB-001: Takes the magic for a big-endian word: refuses the volume; no reader is named: every volume has it, so a reader that is wrong here reads none.
SQUASHFS-SB-002: Reads s_minor before s_major: version 0.4, and refuses the volume; no reader is named: every volume has it, so a reader that is wrong here reads none.
SQUASHFS-SB-011: Looks for each file's blocks behind those of the file before: the copies read other bytes; no reader is named: the flag says how the writer worked and changes nothing that is stored.
A reader with the mistake of SQUASHFS-SB-027 wants the disk to end at bytes_used: refuses the volume.
On this image `no-padding` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
A reader with the mistake of SQUASHFS-SB-036 does not read the tails: the files end in zeros.
On this image `tail-dropped` (silent zeros) of `wrongreaders.py` differs from Linux.
A reader with the mistake of SQUASHFS-SB-049 knows some of the compressors by another number: the mount fails.
On this image `raw-deflate` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
