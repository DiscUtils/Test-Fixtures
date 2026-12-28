# exfat-boot-root-moved

**Facts** (generated from the build log and the tally): a 16 MiB image.

The root directory lies at cluster 100; the old one is still there under another label. What a careless reader does with it: assumes a fixed root cluster (2, or right after the up-case table): reads the old root at cluster 5, which the edit leaves in place, and reports the label GAP instead of NEWROOT (the files read the same from either root). mkfs.exfat and mkexfatfs always put the root right after the up-case table. defrag.exfat always moves the root to cluster 2, with the bitmap behind it, and writes it into both boot sectors and their checksums (from the source, defrag/defrag.c:831, not run). It is not a route here: this image has the root at cluster 100 and a stale root left at cluster 5.
