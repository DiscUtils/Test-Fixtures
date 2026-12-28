# btrfs-inv-log-001-b0

**Facts** (generated from the build log and the tally): a 128 MiB image.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. BTRFS-INV-LOG-001: root block of the log root generation@80 u64 -1. The mistake it shows: Replays a log of an earlier commit, or passes over it and shows the volume without new. Right: refused; with the log left out it opens, without new.

This does not hold here: When super log_root is not 0, the tree block at that logical address, the root of the log root tree, has a correct checksum, header level log_root_level and header generation equal to the super generation + 1. What a careless reader does with it: Replays a log of an earlier commit, or passes over it and shows the volume without new. Right: refused; with the log left out it opens, without new.
