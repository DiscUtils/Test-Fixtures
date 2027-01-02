# ntfs-dmg-boot-007

**Facts** (generated from the build log and the tally): an image.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. NTFS-DMG-BOOT-007. The mistake it shows: a reader that takes sector 0 without checking it reads zero sizes (division by zero or an empty volume); one that never looks at the copy in the last sector loses every file, while a recovering reader lists the volume as on the base.

Sector 0 is zeroed and the copy in the last sector is intact, for readers that take zeros as sizes or that claim to recover from the copy. The server, ntfs-3g, ntfs3, The Sleuth Kit and libfsntfs all refuse it; none of them read the copy here.
