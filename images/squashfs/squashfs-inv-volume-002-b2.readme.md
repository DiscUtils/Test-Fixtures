# squashfs-inv-volume-002-b2

**Facts** (generated from the build log and the tally): an image; SquashFS 3.0, gzip, 131072-byte blocks, 5 inodes, 1 fragment block, an export table.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. SQUASHFS-INV-VOLUME-002: set sb s_major=3. The mistake it shows: no reader is named: the layout is that of 4.0: who does not look at the version gives the right data.

Break of SQUASHFS-INV-VOLUME-002 (s_major is 4 and s_minor is 0 (the kernel compares both as signed short: it refuses major != 4 and minor 1..0x7FFF; minor 0x8000..0xFFFF reads as negative and passes the check)): set sb s_major=3.
No reader is named: the layout is that of 4.0: who does not look at the version gives the right data.
