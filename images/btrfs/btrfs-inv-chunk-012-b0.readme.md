# btrfs-inv-chunk-012-b0

**Facts** (generated from the build log and the tally): a 256 MiB image.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. BTRFS-INV-CHUNK-012: array entry 0 stripe 0 offset@73 u64 209715200 device 1 byte 209747968 the chunk tree's root@0 from block at 63995904 @0:16384. The mistake it shows: Lets the chunk tree's item take the place of the array's entry and never sees that they differ: the files are listed. Right: refused.

This does not hold here: A system chunk array entry is byte for byte the chunk item of the same logical start in the chunk tree. What a careless reader does with it: Lets the chunk tree's item take the place of the array's entry and never sees that they differ: the files are listed. Right: refused.
