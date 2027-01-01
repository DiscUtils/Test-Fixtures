# btrfs-chk-csum-012

**Facts** (generated from the build log and the tally): a 128 MiB image.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. BTRFS-CHK-CSUM-012: root block of tree 5 csum@0 flip --stale root block of tree 5. The mistake it shows: Opens the volume and shows an empty root, without a word on the block that it left out.

This does not hold here: Every tree block has, in each copy, in its first csum_size bytes the checksum (of the super block's csum_type) of bytes 32 to the end of the node. What a careless reader does with it: Leaves the block out and shows an empty root as sound. Right: the volume does not open, or everything reads.
