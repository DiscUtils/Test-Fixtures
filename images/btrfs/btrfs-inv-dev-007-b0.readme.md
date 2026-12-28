# btrfs-inv-dev-007-b0

**Facts** (generated from the build log and the tally): a 256 MiB image.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. BTRFS-INV-DEV-007: (0, 250, 0) of tree 4 replace_state@32 u64 3. The mistake it shows: Takes the target of a replace that was given up for a member and reads what was copied so far. Right: refused, as long as that disk is among the others.

This does not hold here: A replace target device (devid 0) is present only when the dev tree holds a replace item of the right size in state STARTED (1) or SUSPENDED (4). What a careless reader does with it: Takes the target of a replace that was given up for a member and reads what was copied so far. Right: refused, as long as that disk is among the others.
