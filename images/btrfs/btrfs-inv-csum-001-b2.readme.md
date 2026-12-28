# btrfs-inv-csum-001-b2

**Facts** (generated from the build log and the tally): a 256 MiB image.

This does not hold here: Each stored sector (in every copy) of a data extent referenced by a file without NODATASUM, the compressed sectors of a compressed extent included, matches its entry in the checksum tree. What a careless reader does with it: Rebuilds the bad sector from the parity and returns it without a second look: garbage. Right: an error for the first 4 KiB of big, the rest reads.
