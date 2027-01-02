# reiser3-val-log-superblock

**Facts** (generated from the build log and the tally): a 64 MiB image.

The newest superblock is in the log, with another root block and a higher tree than the one at its place. A reader that replays the log but keeps the superblock it read before goes on with the old root block; its user sees an old or broken tree.
