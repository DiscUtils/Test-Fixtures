# btrfs-inv-log-002-b0

**Facts** (generated from the build log and the tally): a 128 MiB image.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. BTRFS-INV-LOG-002: (*, 72, 4) of the log of 5 end@0 u64 0. The mistake it shows: Asks for the range behind the end and gets the same one again, for ever; or takes it for empty and still shows f03. Right: an error, or the volume without the log.

This does not hold here: The end field of a DIR_LOG_INDEX item (the last directory index of its range) is not below the item's key offset (the first index). What a careless reader does with it: Asks for the range behind the end and gets the same one again, for ever; or takes it for empty and still shows f03. Right: an error, or the volume without the log.
