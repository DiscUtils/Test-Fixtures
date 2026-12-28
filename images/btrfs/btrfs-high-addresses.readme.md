# btrfs-high-addresses

**Facts** (generated from the build log and the tally): a 1 TiB image.

Chunks at addresses above 16 TiB, and on the disk above 4 GiB. What a careless reader does with it: Keeps an address, a place on the disk or the number of a 4 KiB block in 32 bits: other bytes, or an address in no chunk. Right: `big` and `d/nested`.
