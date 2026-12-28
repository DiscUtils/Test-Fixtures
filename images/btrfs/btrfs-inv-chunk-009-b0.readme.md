# btrfs-inv-chunk-009-b0

**Facts** (generated from the build log and the tally): a 256 MiB image.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. BTRFS-INV-CHUNK-009: super sys_chunk_array_size@160 u32 2049. The mistake it shows: Takes the one real entry, stops at the zeros behind it and lists the files. Right: refused, the array has 2048 bytes.

This does not hold here: The super block's sys_chunk_array_size is at least 97 (one disk key of 17 bytes and one chunk with one stripe of 80 bytes) and at most 2048. What a careless reader does with it: Takes the one real entry, stops at the zeros behind it and lists the files. Right: refused, the array has 2048 bytes.
