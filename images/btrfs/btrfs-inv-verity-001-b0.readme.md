# btrfs-inv-verity-001-b0

**Facts** (generated from the build log and the tally): a 128 MiB image.

This does not hold here: The verity descriptor header item has both reserved words 0, and its size equals the number of descriptor bytes stored in the VERITY_DESC items from key offset 1 on. What a careless reader does with it: Never looks at the descriptor and returns v, or reads 512 bytes where 256 are stored. Right: v does not open.
