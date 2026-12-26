# squashfs-sb-059

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 2 inodes, superblock at byte 5536, 1 fragment block, an export table.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. SQUASHFS-SB-059: squashfs:layout.streamed & !squashfs:sb.magic_at_zero & !squashfs:sb.offset=4096. The mistake it shows: a streamed image: byte 0 has only the placeholder magic 0x53515348, and the superblock is the last 96 bytes of the disk, directly behind the tables at byte 5536 (its bytes_used). Wrong: a volume that opens without the file or with other content. A reader that takes the superblock from the end, as unsquashfs 4.7.5 does, is the lenient one. That is the strict answer. A lenient reader opens it, and gives exactly what the manifest says for one.

SQUASHFS-SB-059: Streamed image without padding (-stream -nopad): the real superblock follows the last table directly, at file offset bytes_used.
The file has 5316 bytes, so that the superblock at byte 5536 ends the disk at 5632 (11 sectors) with nothing behind it. unsquashfs 4.7.5 finds it there and unpacks `/f`.
