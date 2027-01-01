# xfs-chk-super-024

**Facts** (generated from the build log and the tally): a 128 MiB image.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. XFS-CHK-SUPER-024: At byte 192 of the image, 1 byte got the value 1. At byte 0 of the image, 4 bytes got the value 0. The mistake it shows: looks for folder blocks of 8192 bytes: names in d are lost; right is a refusal. That is the strict answer. A lenient reader opens it, and gives exactly what the manifest says for one.

The first sector is what is left of the superblock of an older volume: its magic number is wiped, and it states folder blocks of 8192 bytes where the volume has 4096. The rest of the volume is sound.

The break: At byte 192 of the image, 1 byte got the value 1. At byte 0 of the image, 4 bytes got the value 0.

Linux 7.3 refuses the volume. The kernel says: `Invalid superblock magic number`. `xfs_repair` finds it and repairs it without a loss.
