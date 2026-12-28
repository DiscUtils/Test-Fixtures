# btrfs-replacing-no-source

**Facts** (generated from the build log and the tally): a 256 MiB image.

A stopped replace without its source: the disk of the target is written in part. What a careless reader does with it: Reads the source's stripes from the target, which has few of them: wrong bytes. Right: an error for what lay on device 1.
