# btrfs-inv-dev-002-b0

**Facts** (generated from the build log and the tally): a 256 MiB image.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. BTRFS-INV-DEV-002: device item 2 devid@0 u64 1. The mistake it shows: Files both devices under number 1: half of big comes from the wrong one, or the second is missing. Right: refused.

This does not hold here: A device item in the chunk tree has key objectid 1, an item size of 98 (btrfs_dev_item) and a devid equal to its key offset. What a careless reader does with it: Files both devices under number 1: half of big comes from the wrong one, or the second is missing. Right: refused.
