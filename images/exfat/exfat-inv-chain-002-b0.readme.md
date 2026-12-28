# exfat-inv-chain-002-b0

**Facts** (generated from the build log and the tally): a 16 MiB image.

This does not hold here: A file's FAT chain reaches its end mark no earlier than the cluster that covers DataLength. What a careless reader does with it: stops at the end mark and returns a silently cut file, or zeros for the rest, with no error.
