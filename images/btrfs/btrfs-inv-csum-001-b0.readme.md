# btrfs-inv-csum-001-b0

**Facts** (generated from the build log and the tally): a 128 MiB image.

This does not hold here: Each stored sector (in every copy) of a data extent referenced by a file without NODATASUM, the compressed sectors of a compressed extent included, matches its entry in the checksum tree. What a careless reader does with it: Returns the bad byte, or gives up the whole file. Right: an error for the first 4 KiB of data.bin alone.
