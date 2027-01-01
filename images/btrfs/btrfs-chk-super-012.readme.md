# btrfs-chk-super-012

**Facts** (generated from the build log and the tally): a 128 MiB image.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. BTRFS-CHK-SUPER-012: super magic@64 0000000000000000. The mistake it shows: Does not test the magic, or turns to the copy at 64 MiB, and lists the files. Right: no Btrfs volume.

This does not hold here: The primary super block at byte 65536 of each device holds the magic _BHRfS_M at offset 64; no other copy stands in for it. What a careless reader does with it: Does not test the magic, or turns to the copy at 64 MiB, and lists the files. Right: no Btrfs volume.
