# btrfs-inv-tree-009-b0

**Facts** (generated from the build log and the tally): a 128 MiB image.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. BTRFS-INV-TREE-009: header of extent at 0 of path /b.txt offset@17 from header of extent at 0 of path /a.txt @17:4. The mistake it shows: Reads the item where its header says, which is the place of another one: b.txt has the bytes of a.txt. Right: the leaf is refused, and with this root the volume.

This does not hold here: A leaf's item data is contiguous downward from the block end (item 0 ends at nodesize - 101, each later item ends where the one before starts) and does not overlap the item header array. What a careless reader does with it: Reads the item where its header says: small.txt is shifted by a byte. Right: the leaf is refused, and with this root the volume.
