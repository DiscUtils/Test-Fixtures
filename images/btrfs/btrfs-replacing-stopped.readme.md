# btrfs-replacing-stopped

**Facts** (generated from the build log and the tally): a 256 MiB image.

A replace of the first device that a crash stopped: the third disk is its half written target, device 0. What a careless reader does with it: Refuses device number 0, or a disk more than num_devices, or reads from the target what was not copied yet; or counts the target in the volume's size. Right: devices 1 and 2, 512 MiB.
