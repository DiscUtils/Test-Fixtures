# btrfs-val-device-002

**Facts** (generated from the build log and the tally): a 256 MiB image.

A volume of devices 2 and 4. What a careless reader does with it: Finds a device by its number less 1, or counts from 1 to num_devices: one is not found and the volume does not open. Right: devices 2 and 4.
