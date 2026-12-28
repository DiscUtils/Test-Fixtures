# btrfs-inv-file-005-b0

**Facts** (generated from the build log and the tally): a 128 MiB image.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. BTRFS-INV-FILE-005: extent at 0 of path /r encryption@17 u8 1. The mistake it shows: Does not look at the byte and returns what is stored as the file's data. A gate. Right: refused.

This does not hold here: The encryption byte of a file extent item is 0. What a careless reader does with it: Does not look at the byte and returns what is stored as the file's data. A gate. Right: refused.
