# btrfs-inv-sb-004-b0

**Facts** (generated from the build log and the tally): a 128 MiB image.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. BTRFS-INV-SB-004: super flags@56 u64 +0x4000000000000. The mistake it shows: Gate. Ignores a flag that it does not know and lists the files. Right: refused.

This does not hold here: flags of the super block holds no bit outside WRITTEN, RELOC, ERROR, SEEDING, METADUMP and METADUMP_V2, except these bits that btrfstune leaves when stopped midway: CHANGING_FSID_V2 (BTRFS-DEV-009), CHANGING_DATA_CSUM, CHANGING_META_CSUM and CHANGING_BG_TREE. What a careless reader does with it: Gate. Ignores a flag that it does not know and lists the files. Right: refused.
