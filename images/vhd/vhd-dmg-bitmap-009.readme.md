# vhd-dmg-bitmap-009

**Facts:** files `disk.vhd` (image, 8405504 bytes). It is a disk of 8 MiB with 512-byte sectors: the content of the disk at 2097152+2097152; zeros elsewhere.

VHD-DMG-BITMAP-009: vhd-util set -f marker rewrote the batmap header with 1024 bytes: the first 512 bytes of the map, which had a bit for each full block, are zero and the old checksum no longer matches; BAT, bitmaps and data are sound. Written: header, marker and 512 zero bytes; not written: the map and a new checksum. A reader that refuses the disk because the checksum of the optional batmap is wrong loses a disk whose data is sound.

Read by Windows Server 2025, with the data that was written.
