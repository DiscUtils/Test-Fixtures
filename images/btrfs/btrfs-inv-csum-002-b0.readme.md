# btrfs-inv-csum-002-b0

**Facts** (generated from the build log and the tally): a 128 MiB image.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. BTRFS-INV-CSUM-002: extent at 0 of path /small.txt inline data@21 flip --stale root block of tree 5. The mistake it shows: Reads the block all the same and returns a changed byte of small.txt, which lies in it. Right: the tree's root fails its checksum in both copies, and the volume does not open.

This does not hold here: Every tree block has, in each copy, in its first csum_size bytes the checksum (of the super block's csum_type) of bytes 32 to the end of the node. What a careless reader does with it: Reads the block all the same: the contents are sound, so a reader that skips the test shows both files. Right: the tree's root fails its checksum in both copies, and the volume does not open.
