# squashfs-chk-super-010

**Facts** (generated from the build log and the tally): an image; No SquashFS superblock.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. SQUASHFS-CHK-SUPER-010: bytes raw:0 00000000. The mistake it shows: A reader that does not test the magic opens an image that is not marked as SquashFS and lists f, g, p and q instead of refusing it.

Break of SQUASHFS-CHK-SUPER-010 (s_magic is 0x73717368 (stored bytes 68 73 71 73, 'hsqs')): bytes raw:0 00000000.
A reader with the mistake does not look at the magic: opens the volume.
On this image `magic-ignored` (opens what has to be refused) of `wrongreaders.py` differs from Linux.
