# ntfs-grd-boot-005

**Facts** (generated from the build log and the tally): an image.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. NTFS-GRD-BOOT-005: 11 0000. The mistake it shows: a reader that assumes 512 bytes per sector instead of checking the field lists the whole volume as on the base, where a right reader refuses it (or recovers from the copy in the last sector); one that divides by the field crashes. Lenient answer only: the data returned is the true data.

An edit of ntfs-val-lnx-base for NTFS-GRD-BOOT-005: the bytes-per-sector field is zero. A reader that assumes 512 lists everything, so only its leniency shows: the data it returns is the true data (a gate). Windows Server 2025 does not mount it and does not fall back to the copy of the boot sector.
