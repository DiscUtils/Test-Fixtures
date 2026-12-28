# btrfs-inv-sb-009-b0

**Facts** (generated from the build log and the tally): a 128 MiB image.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. BTRFS-INV-SB-009: super bytenr@48 u64 67108864 super generation@72 from backup root -1 @8:8 super root@80 from backup root -1 @0:8 super root_level@198 from backup root -1 @152:1. The mistake it shows: Does not compare the field, takes a copy that is one transaction old for the primary and returns the bytes that small.txt had before. Right: refused.

This does not hold here: The bytenr field of a super block equals the byte offset on the device at which that copy lies: 65536 for the primary. What a careless reader does with it: Does not compare the field and takes a copy at the wrong place for the primary. Right: refused.
