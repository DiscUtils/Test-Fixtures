# exfat-inv-boot-014-b0

**Facts** (generated from the build log and the tally): a 1 MiB image.

This does not hold here: VolumeLength is at least 2^20 / 2^BytesPerSectorShift sectors (1 MiB). What a careless reader does with it: skips the lower bound of VolumeLength and opens a volume that must be refused.
