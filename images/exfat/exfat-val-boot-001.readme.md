# exfat-val-boot-001

**Facts** (generated from the build log and the tally): a 64 MiB image.

Sectors of 4096 bytes. What a careless reader does with it: a reader assumes 512-byte sectors, or looks for the signature at the sector end, and rejects the volume or computes wrong offsets; or scales the sector positions but keeps 128 FAT entries or 16 directory entries per sector: the entry of cluster 206 is then read from the wrong FAT sector (/a.bin cut short or failing) and only the files in the first 512 bytes of the root sector are listed. Linux switches its block size to the volume's sector size (refused only when that is smaller than the device's logical block size). With a sector above 512 bytes mkfs leaves bytes 512 to the end of the boot sector zero. Run at 1024, 2048 and 4096 with these files: Linux 7.3 read them all, fsck.exfat -y exit 0.
