# btrfs-inv-chunk-013-b0

**Facts** (generated from the build log and the tally): a 256 MiB image.

This does not hold here: Every logical address that a tree pointer, super block root pointer (root, chunk_root, log_root when not 0), root item or file extent (disk_bytenr not 0) refers to lies inside a chunk, and every block of the chunk tree lies in a chunk that has an entry in the system chunk array. What a careless reader does with it: Takes the address for a place on the device, or the nearest chunk for the right one: big returns bytes of nested. Right: the volume opens, big gives an error, the others read.
