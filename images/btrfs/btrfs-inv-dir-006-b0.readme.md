# btrfs-inv-dir-006-b0

**Facts** (generated from the build log and the tally): a 128 MiB image.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. BTRFS-INV-DIR-006: dir item of path /d/apple type@29 u8 9 dir index of path /d/apple type@29 u8 9. The mistake it shows: Lists apple as an object of a kind that there is not, or as a file. Right: refused.

This does not hold here: The type byte of a DIR_ITEM or DIR_INDEX record, without the 0x80 bit, is 1 to 7. What a careless reader does with it: Lists apple as an object of a kind that there is not, or as a file. Right: refused.
