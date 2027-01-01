# squashfs-chk-super-011

**Facts** (generated from the build log and the tally): an image; SquashFS 5.0, gzip, 131072-byte blocks, 5 inodes, 1 fragment block, an export table.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. SQUASHFS-CHK-SUPER-011: set sb s_major=5. The mistake it shows: A reader that ignores s_major and s_minor opens a volume of the unknown version 5.0 and lists f, g, p and q instead of refusing it.

Break of SQUASHFS-CHK-SUPER-011 (s_major is 4 and s_minor is 0 (the kernel compares both as signed short: it refuses major != 4 and minor 1..0x7FFF; minor 0x8000..0xFFFF reads as negative and passes the check)): set sb s_major=5.
A reader with the mistake does not look at the version: opens the volume.
On this image `version-ignored` (opens what has to be refused) of `wrongreaders.py` differs from Linux.
