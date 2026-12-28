# btrfs-inv-comp-006-b0

**Facts** (generated from the build log and the tally): a 128 MiB image.

This does not hold here: The disk_num_bytes of a compressed regular file extent item is at most 131072 (128 KiB). What a careless reader does with it: Reads as much as the field says into a buffer of 128 KiB, or finds the stream's end early and returns g as sound. Right: an error for g.
