# exfat-upcase-in-pieces

**Facts** (generated from the build log and the tally): a 64 MiB image.

The up-case table's chain is not contiguous. What a careless reader does with it: reads the table as a contiguous run from FirstCluster (as Linux does) instead of following the FAT, gets foreign bytes, and uses a wrong or substitute table so look-ups by the volume's mappings fail. A reader that reads contiguously and verifies no checksum (relan) takes zeros from cluster 4 and loses Ａ.TXT. exfat-spec section 7.2.3: FirstCluster heads a FAT chain.
