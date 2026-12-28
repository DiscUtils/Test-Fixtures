# exfat-upcase-longer

**Facts** (generated from the build log and the tally): a 64 MiB image.

Words behind the one that completes the up-case table. What a careless reader does with it: stops checksumming where the 65536th mapping is reached (as Linux does) or indexes past 65536 entries, so the valid table is rejected or an out-of-range error is raised and names do not open by the volume's mappings. exfat-spec section 7.2.2: TableChecksum covers the table that DataLength describes.
