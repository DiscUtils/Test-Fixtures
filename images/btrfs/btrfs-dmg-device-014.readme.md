# btrfs-dmg-device-014

**Facts** (generated from the build log and the tally): a 256 MiB image.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. BTRFS-DMG-DEVICE-014: btrfs:dev.seed_missing>=1. The mistake it shows: Shows a volume whose old files are zeros. Right: a refusal that names the missing seed.

A volume that grew on a seed, without the seed. What a careless reader does with it: Shows a volume whose old files are zeros. Right: a refusal that names the missing seed.
