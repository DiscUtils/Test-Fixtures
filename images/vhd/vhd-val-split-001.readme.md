# vhd-val-split-001

**Facts:** files `split6.vhd` (image, 2098688 bytes), `split6.v01` (extent, 2098688 bytes), `split6.v02` (extent, 2098688 bytes). It is a disk of 6154 KiB with 512-byte sectors: given bytes at 0+6291456; zeros elsewhere.

**Two answers are right:** the disk reads exactly as the listing, or it is refused with an error (Windows itself does not open split disks).

VHD-VAL-SPLIT-001: One dynamic disk stored as .vhd, .v01 and .v02, plain byte ranges of one image, the footer only at the end of the last piece and a block across each cut. A reader that opens only the named file, as if it were the whole disk, gives errors or zeros for the blocks that lie in the other pieces.

Virtual PC 2004 SP1 wrote one joined disk. The three pieces are our cut, not the writer's, and Virtual PC read every sector from them. A disk that it splits itself, near 2 or 4 GiB, has the same form: plain byte ranges of one image, with a cut inside a block. So the content is written, and that the pieces make one disk rests on the specification and on Virtual PC's reading. Windows Server 2025 itself does not open split disks, so a reader may refuse them.

Read by Virtual PC 2004 SP1, which converted it to a fixed disk with every sector as written.
