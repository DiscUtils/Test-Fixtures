# btrfs-inv-dev-006-b0

**Facts** (generated from the build log and the tally): a 256 MiB image.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. BTRFS-INV-DEV-006: device item 1 generation@44 u64 +1. The mistake it shows: Uses a seed that is not in the state that the sprout was made from. Right: refused.

This does not hold here: A seed device's super generation equals the generation in that device's item in the sprout's chunk tree. What a careless reader does with it: Uses a seed that is not in the state that the sprout was made from. Right: refused.
