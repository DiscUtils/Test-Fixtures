# squashfs-sb-040

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 5 inodes, superblock at byte 4096, 1 fragment block, an export table.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. SQUASHFS-SB-040: squashfs:layout.streamed & squashfs:sb.offset>=4096 & !squashfs:sb.magic_at_zero. The mistake it shows: a streamed image: byte 0 has only the placeholder magic 0x53515348, and the superblock lies behind the tables at byte 4096. Wrong: a volume that opens without the files or with other content. A reader that finds the superblock at byte 4096 and gives the true files is the lenient one. That is the strict answer. A lenient reader opens it, and gives exactly what the manifest says for one.

SQUASHFS-SB-040: Streamed image (mksquashfs writing to a pipe): superblock written after the tables at a 4096-aligned position, not at offset 0.
The superblock is at byte 4096, where mksquashfs aligns it without `-nopad`. It never ends on a multiple of 512, so zeros fill the last sector of the disk, and unsquashfs, which looks in the last 96 bytes, does not find it. squashfs-sb-059 is the form that ends the disk.
