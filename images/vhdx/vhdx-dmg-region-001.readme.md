# vhdx-dmg-region-001

**Facts:** files `disk.vhdx` (image, 6291456 bytes). It is a disk of 8 MiB with 512-byte sectors: the content of the disk at 0+1048576; the content of the disk at 2097152+1048576; zeros elsewhere.

VHDX-DMG-REGION-001: The region table at 192 KiB reads as zeros; the copy at 256 KiB is sound. A reader that reads only the first copy refuses a disk that can be read in full.

The specification keeps two copies of the region table, each with its own signature and checksum, and the second is sound: the answer rests on that. Windows reads the disk. qemu, libvhdi and 7-Zip refuse it.

Read by Windows Server 2025, with the data that was written.
