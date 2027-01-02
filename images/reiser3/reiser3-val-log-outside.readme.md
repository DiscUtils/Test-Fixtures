# reiser3-val-log-outside

**Facts** (generated from the build log and the tally): a 64 MiB image.

The log is on a second disk, with transactions to replay. A reader that opens only the main device of a volume with its log elsewhere does not replay the waiting transactions and does not say so; its user sees old names and data as if they were current.
