# btrfs-inv-dev-003-b0

**Facts** (generated from the build log and the tally): a 256 MiB image.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. BTRFS-INV-DEV-003: device item 1 total_bytes@8 u64 +1048576 super total_bytes@112 u64 +1048576 super dev_item.total_bytes@209 u64 +1048576. The mistake it shows: Opens an image that was cut short, and fails or returns zeros where its end is missing. Right: refused.

This does not hold here: A device item's total_bytes is not larger than the size of its device. What a careless reader does with it: Opens an image that was cut short, and fails or returns zeros where its end is missing. Right: refused.
