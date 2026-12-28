# btrfs-convert-unaligned

**Facts** (generated from the build log and the tally): a 256 MiB image.

A volume of btrfs-convert 4.1: tree blocks at addresses that are no multiple of their size. What a careless reader does with it: Wants every tree block at a multiple of the node size and refuses it, or reads the node around it. Right: every file.
