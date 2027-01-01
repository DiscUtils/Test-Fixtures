# btrfs-val-extent-013

**Facts** (generated from the build log and the tally): a 7 GiB image.

An ext4 volume that btrfs-convert changed: the old volume is one sparse file of its size. What a careless reader does with it: Cuts offsets to 32 bits, reads holes as data, or takes the file for a plain copy of the device: a short file, or the new super block at 65536. Right: the old volume, byte for byte.
