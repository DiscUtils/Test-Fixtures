# btrfs-chk-csum-010

**Facts** (generated from the build log and the tally): a 128 MiB image.

This does not hold here: Each stored sector (in every copy) of a data extent referenced by a file without NODATASUM, the compressed sectors of a compressed extent included, matches its entry in the checksum tree. What a careless reader does with it: Gives up the whole file or the volume over one bad sector. Right: an error for the first 4 KiB of data.bin alone, or its bytes from a reader that says so.
