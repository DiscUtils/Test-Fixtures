# exfat-inv-chain-001-b0

**Facts** (generated from the build log and the tally): a 16 MiB image.

This does not hold here: A FAT cluster chain ends with exactly FFFFFFFFh, never with another value above FFFFFFF7h. What a careless reader does with it: accepts only FFFFFFFFh as the end, follows FFFFFFF8h as a cluster and refuses the volume or loses the listing.
