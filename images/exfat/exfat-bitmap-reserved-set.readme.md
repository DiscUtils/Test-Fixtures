# exfat-bitmap-reserved-set

**Facts** (generated from the build log and the tally): a 16 MiB image.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. EXFAT-BITMAP-007: exfat:bitmap.flags=2 & exfat:bitmap.reserved. The mistake it shows: Compares the whole byte with 0 (as Linux does) or takes bit 1 as NoFatChain, and finds no bitmap or refuses the volume. Right: read the volume; only bit 0 is defined (spec 7.1.2) and reserved fields are allowed to hold other bytes. Linux takes only a bitmap entry whose flags byte is exactly 00h (balloc.c:149) and fails the mount with 'failed to load alloc-bitmap'; fsck.exfat does not test the flags or the reserved bytes; relan ignores the flags.

The bitmap entry's reserved flag and bytes are not zero: the driver finds no bitmap and refuses a valid volume. What a careless reader does with it: compares the whole byte with 0 (as Linux does) or takes bit 1 as NoFatChain, and finds no bitmap or refuses the volume.
