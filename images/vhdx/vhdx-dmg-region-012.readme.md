# vhdx-dmg-region-012

**Facts:** files `disk.vhdx` (image, 3145728 bytes). It is no disk that opens.

**Refused:** the whole disk: the BAT region lies outside the file.

VHDX-DMG-REGION-012: The file ends at 3 MiB, right in front of the BAT region; headers, log, region tables and metadata are whole, in the order in which Windows lays them out. A reader that takes the missing table for zeros shows an empty disk of the right size instead of an error.

Read by Windows Server 2025, with an error, as expected.
