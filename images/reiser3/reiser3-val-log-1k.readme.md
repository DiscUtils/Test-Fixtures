# reiser3-val-log-1k

**Facts** (generated from the build log and the tally): a 32 MiB image.

Blocks of 1024 bytes and a log whose length is no power of two, with transactions to replay. A reader that wraps log positions with a bit mask, or skips logs whose length is no power of two, does not replay the log of a volume with 1024-byte blocks (8125 blocks); its user sees the state before the last changes.
