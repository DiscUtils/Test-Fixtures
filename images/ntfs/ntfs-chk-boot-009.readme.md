# ntfs-chk-boot-009

**Facts** (generated from the build log and the tally): an image.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. NTFS-CHK-BOOT-009: 3 2d4656452d46532d; 16776707 2d4656452d46532d. The mistake it shows: Accepts a volume whose OEM id is not NTFS's because the rest of the boot sector has the shape of an NTFS one: mounts it as NTFS and lists the plain volume under it.

The boot sector and its copy carry the OEM id -FVE-FS- (BitLocker's signature) over an otherwise plain NTFS volume, so a reader has to refuse by the signature alone. It is a stand-in, not a real BitLocker disk, which has a FAT32-shaped boot sector.
