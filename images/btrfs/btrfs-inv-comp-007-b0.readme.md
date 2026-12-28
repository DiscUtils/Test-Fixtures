# btrfs-inv-comp-007-b0

**Facts** (generated from the build log and the tally): a 128 MiB image.

This does not hold here: The stream of a compressed inline extent decompresses to at least ram_bytes bytes. What a careless reader does with it: Fills the short output with zeros, as in an extent: 100 letters, then zeros. Right: an error for i.
