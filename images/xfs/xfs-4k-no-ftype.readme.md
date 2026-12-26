# xfs-4k-no-ftype

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, crc, lazysbcount, projid32; an internal log of 16384 blocks, clean.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. XFS-INODE-085: xfs:sb.version=5 & xfs:inode.v3_flushiter>0 & !xfs:inode.internal. The mistake it shows: opens the volume but takes the flush counter at offset 24 of a version 3 inode as the 64-bit extent count although the NREXT64 flag is clear, or leaves out objects or returns wrong bytes without an error. That is the strict answer. A lenient reader opens it, and gives exactly what the manifest says for one.

A version 5 volume from the first kernel that had them, before directory entries got a byte for the file type. Its feature field for incompatible changes is 0. There is a directory in the inode, one in a single block and one with a leaf block.

A reader that expects the type byte on every version 5 volume reads the inode numbers of the short directory one byte off, and gets the lengths of the entries in the blocks wrong.

Linux 3.10 raises a flush counter in every inode it writes, in two bytes that later kernels want to be zero in a version 5 inode. Linux 7.3 therefore refuses this volume at its root directory. The bytes are left as the writer wrote them. A reader that does not check them can read everything here.
