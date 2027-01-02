# reiser3-val-log-at-10000

**Facts** (generated from the build log and the tally): a 128 MiB image.

A log that begins at block 10000, with transactions to replay. A reader that computes the place of the log instead of reading it from the superblock takes other blocks for the log; its user sees the state before the last changes.
