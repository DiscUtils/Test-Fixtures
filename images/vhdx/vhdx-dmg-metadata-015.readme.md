# vhdx-dmg-metadata-015

**Facts:** files `disk.vhdx` (image, 6291456 bytes). It is no disk that opens.

**Refused:** the open of the disk.

VHDX-DMG-METADATA-015: The 4 KiB sector that holds the values of all metadata items reads as zeros: block size, disk size and sector sizes are 0; the metadata table, region tables, BAT and data are whole. A reader that divides by the block size or the sector size without a test crashes, or shows a disk of size 0 instead of an error.

Read by Windows Server 2025, with an error, as expected.
