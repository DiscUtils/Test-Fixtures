# exfat-inv-dir-002-b0

**Facts** (generated from the build log and the tally): a 16 MiB image.

This does not hold here: The FirstCluster of a subdirectory is not the first cluster of the root directory or of a directory on the path to it. What a careless reader does with it: recurses without end when walking the tree.
