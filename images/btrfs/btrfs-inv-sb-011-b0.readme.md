# btrfs-inv-sb-011-b0

**Facts** (generated from the build log and the tally): a 128 MiB image.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. BTRFS-INV-SB-011: super leafsize@152 u32 4096. The mistake it shows: Cuts the leaves at 4096 bytes and finds no item's data, or ignores the field and lists the files. Right: refused.

This does not hold here: The __unused_leafsize field of the super block (offset 152, 4 bytes, the former leafsize) equals nodesize. What a careless reader does with it: Cuts the leaves at 4096 bytes and finds no item's data, or ignores the field and lists the files. Right: refused.
