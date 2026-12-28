# btrfs-inv-chunk-010-b0

**Facts** (generated from the build log and the tally): a 256 MiB image.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. BTRFS-INV-CHUNK-010: super sys_chunk_array_size@160 u32 128. The mistake it shows: Reads the entry's last byte from behind the declared end and lists the files. Right: refused, the entry is cut short.

This does not hold here: Every system chunk array entry (disk key, chunk and all its stripes) ends at or before sys_chunk_array_size. What a careless reader does with it: Reads the entry's last byte from behind the declared end and lists the files. Right: refused, the entry is cut short.
