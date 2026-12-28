# btrfs-inv-dev-008-b0

**Facts** (generated from the build log and the tally): a 256 MiB image.

This does not hold here: The super block's num_devices equals the number of device items in the chunk tree. What a careless reader does with it: Waits for a second device and refuses a volume that is whole. Right: counts the device items, warns, and reads all files.
