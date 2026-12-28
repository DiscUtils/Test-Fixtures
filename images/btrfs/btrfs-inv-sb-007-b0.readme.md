# btrfs-inv-sb-007-b0

**Facts** (generated from the build log and the tally): a 128 MiB image.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. BTRFS-INV-SB-007: super root_level@198 u8 8. The mistake it shows: Takes the level for an index into a path of eight, or goes down eight levels from a leaf. Right: refused.

This does not hold here: root_level, chunk_root_level and log_root_level of the super block are below 8. What a careless reader does with it: Takes the level for an index into a path of eight, or goes down eight levels from a leaf. Right: refused.
