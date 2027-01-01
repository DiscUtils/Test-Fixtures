# ntfs-dmg-mft-006

**Facts** (generated from the build log and the tally): an image.

An edit of ntfs-val-lnx-base for NTFS-DMG-MFT-006: the copy of the volume's record in the MFT mirror names the volume MIRRCASE, while the record in the MFT still says CORPUS. A reader that prefers or merges the mirror over a sound record reports the wrong label. Windows Server 2025 reads CORPUS and every file as on the base, and its chkdsk reports errors in the MFT mirror.
