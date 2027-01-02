# reiser3-val-log-4096

**Facts** (generated from the build log and the tally): a 64 MiB image.

A log of 4096 blocks with transactions to replay, and file data where a standard log would end. A reader that takes the log length as 8192 blocks looks for the journal header at the wrong block when the superblock gives another length; its user sees the state before the last changes.
