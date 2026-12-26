# squashfs-sb-061

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 4096-byte blocks, 0 inodes.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. SQUASHFS-SB-061: squashfs:sb.unfinished. The mistake it shows: takes the empty superblock for an empty volume: goes on where the mount must fail; no reader is named: there is no superblock of the volume to find.

SQUASHFS-SB-061: Image cut off before the final superblock write (gensquashfs or tar2sqfs): valid magic, version, block size and compressor id, but inodes 0, no_ids 0, fragments 0, root_inode 0, bytes_used 96 and all six table starts all-ones.
Takes the empty superblock for an empty volume: goes on where the mount must fail; no reader is named: there is no superblock of the volume to find.
