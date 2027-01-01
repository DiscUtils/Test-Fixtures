# btrfs-chk-super-014

**Facts** (generated from the build log and the tally): a 128 MiB image.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. BTRFS-CHK-SUPER-014: super incompat_flags@188 u64 +0x4000000000000000. The mistake it shows: Gate. Ignores an incompatible feature that it does not know and lists the files. Right: refused.

This does not hold here: incompat_flags of the super block holds no bit that the reader does not know. What a careless reader does with it: Gate. Ignores an incompatible feature that it does not know and lists the files. Right: refused.
