# squashfs-file-012

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 4096-byte blocks, 4 inodes, 1 fragment block, an export table, 1 attribute list.

SQUASHFS-FILE-012: Extended regular file with start_block above 2^32 (data beyond 4 GiB in the image); SQUASHFS-FILE-032: Extended (type 9) file inode because the file's data starts at or past 4 GiB (start_block >= 2^32); a basic inode's u32 start_block cannot address it; SQUASHFS-FRAG-028: fragment start_block above 4 GiB (64-bit); SQUASHFS-SB-046: bytes_used above 2^32 (image larger than 4 GiB): the 64-bit bytes_used at offset 40 carries a value whose high dword is nonzero.
A reader with the mistake of SQUASHFS-FILE-012 keeps 32 bits of the place: another file's data.
On this image `start-32` (other data) of `wrongreaders.py` differs from Linux.
A reader with the mistake of SQUASHFS-FILE-032 keeps 32 bits of the place: another file's data.
On this image `start-32` (other data) of `wrongreaders.py` differs from Linux.
A reader with the mistake of SQUASHFS-FRAG-028 keeps 32 bits of the fragment block's place: other bytes.
On this image `fragment-32` (other data) of `wrongreaders.py` differs from Linux.
A reader with the mistake of SQUASHFS-SB-046 keeps 32 bits of bytes_used: every table lies behind it, and the mount fails.
On this image `used-32` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
