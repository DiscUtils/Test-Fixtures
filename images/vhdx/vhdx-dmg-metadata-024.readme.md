# vhdx-dmg-metadata-024

**Facts:** files `disk.vhdx` (image, 6291456 bytes). It is no disk that opens.

**Refused:** the open of the disk.

VHDX-DMG-METADATA-024: The first 4 KiB sector of the metadata table reads as zeros (signature, count and all entries); the items, region tables, BAT and data are intact. A reader that does not check the signature takes the zeros for a table without items and shows an empty disk instead of an error.

Read by Windows Server 2025, with an error, as expected.
