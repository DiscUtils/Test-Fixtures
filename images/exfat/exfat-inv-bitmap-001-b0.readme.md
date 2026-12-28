# exfat-inv-bitmap-001-b0

**Facts** (generated from the build log and the tally): a 16 MiB image.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. EXFAT-INV-BITMAP-001: allocation bitmap entry of the root (identifier 0) DataLength@24 u64le 447. The mistake it shows: Does not check the length, mounts and lists the files of a volume the reference refuses. Right: as Linux (rules.md section 7): the mount is refused. A longer DataLength is the case EXFAT-BITMAP-003, not this rule. fsck.exfat rewrites DataLength as 448, prints clean and exits 1 (trace). relan refuses with -EIO.

This does not hold here: DataLength of the Allocation Bitmap entry is at least ceil(ClusterCount / 8). What a careless reader does with it: does not check the length, mounts and lists the files of a volume the reference refuses.
