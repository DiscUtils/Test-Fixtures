# squashfs-dir-024

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 4096-byte blocks, 202 inodes, an export table.

SQUASHFS-DIR-024: Inode file_size smaller than the stored runs (reader-only): the loop stops when length reaches file_size - 3 bytes, extra runs are ignored.
Reads on behind the file_size: shows the names of a header that the folder does not have; no reader is named: a folder ends at its file_size everywhere, and here too; a reader that goes on behind it reads no ordinary folder.
