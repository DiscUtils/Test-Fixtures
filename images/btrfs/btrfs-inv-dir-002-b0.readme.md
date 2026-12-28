# btrfs-inv-dir-002-b0

**Facts** (generated from the build log and the tally): a 128 MiB image.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. BTRFS-INV-DIR-002: dir index of path /d/apple name_len@27 u16 200. The mistake it shows: Reads the name past the item: lists a name of 200 bytes, `apple` and what lies behind it in the leaf. Right: refused.

This does not hold here: Every btrfs_dir_item record (30-byte header, name and data) lies inside its item. What a careless reader does with it: Reads the name past the item: lists a name of 200 bytes, `apple` and what lies behind it in the leaf. Right: refused.
