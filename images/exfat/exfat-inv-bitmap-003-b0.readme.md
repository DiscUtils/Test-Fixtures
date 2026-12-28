# exfat-inv-bitmap-003-b0

**Facts** (generated from the build log and the tally): a 16 MiB image.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. EXFAT-INV-BITMAP-003: allocation bitmap entry of the root (identifier 0) EntryType@0 u8 0x01. The mistake it shows: Mounts without it and shows a made-up free count (all free or zero) and the files. Right: as Linux (rules.md section 7): the mount is refused, "failed to load alloc-bitmap". fsck.exfat makes no entry and exits 4. relan refuses the mount.

This does not hold here: The root directory holds an Allocation Bitmap entry for the First Allocation Bitmap. What a careless reader does with it: mounts without it and shows a made-up free count (all free or zero) and the files.
