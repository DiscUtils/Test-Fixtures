# btrfs-fsid-change-stopped

**Facts** (generated from the build log and the tally): a 256 MiB image.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. BTRFS-DEV-009: btrfs:dev.changing>=1. The mistake it shows: Ignores the flag and joins the disks of a half changed volume: files where an error is due. Right: a refusal.

A change of the fsid that stopped halfway, marked so in every super block. What a careless reader does with it: Ignores the flag and joins the disks of a half changed volume: files where an error is due. Right: a refusal.
