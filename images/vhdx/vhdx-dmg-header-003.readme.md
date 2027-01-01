# vhdx-dmg-header-003

**Facts:** files `disk.vhdx` (image, 6291456 bytes). It is a disk of 8 MiB with 512-byte sectors: the content of the disk at 0+1048576; the content of the disk at 2097152+1048576; zeros elsewhere.

VHDX-DMG-HEADER-003: One header reads as zeros; the other is sound and is the current one. A reader that wants both headers valid refuses a disk that can be read in full.

Read by Windows Server 2025, with the data that was written.
