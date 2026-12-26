# squashfs-inv-volume-001-b1

**Facts** (generated from the build log and the tally): an image; No SquashFS superblock.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. SQUASHFS-INV-VOLUME-001: bytes raw:0 73717368. The mistake it shows: no reader is named: who takes the big-endian magic for the old format reads nothing sensible, who passes over it gives the right data.

Break of SQUASHFS-INV-VOLUME-001 (s_magic is 0x73717368 (stored bytes 68 73 71 73, 'hsqs')): bytes raw:0 73717368.
No reader is named: who takes the big-endian magic for the old format reads nothing sensible, who passes over it gives the right data.
