# btrfs-val-compress-012

**Facts** (generated from the build log and the tally): a 128 MiB image.

A volume that mkfs.btrfs filled from a folder: a zlib extent that is longer than its data, and one that ends inside a sector. What a careless reader does with it: Reads at most ram_bytes of the stream, or refuses an extent that is longer than its data: the last 8 KiB are lost. Right: 136 KiB.
