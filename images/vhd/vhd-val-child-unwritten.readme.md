# vhd-val-child-unwritten

**Facts:** files `disk.vhd` (image, 81920 bytes), `parent.vhd` (parent, 4210688 bytes). It is a disk of 8 MiB with 512-byte sectors: the content of the parent at 0+1048576; the content of the parent at 6291456+2097152; zeros elsewhere.

VHD-VAL-BAT-003: A differencing disk whose entry is 0xFFFFFFFF for a block that holds data in the parent. A reader that returns zeros for an unused entry of a differencing disk, as it does for a dynamic one, shows zeros where the parent holds data.

VHD-VAL-BAT-005: Table Offset points behind a gap or other data, so the BAT does not follow the dynamic header directly. A reader that takes the BAT at the fixed offset 1536 uses other bytes as entries and returns wrong data or errors for every block.

VHD-VAL-PARENT-007: Platform Data Space holds 512 or a multiple of it as a count of bytes, while the text defines a count of sectors. A reader that takes it as sectors reserves or reads 512 times too much, finds the area past the end of the file and refuses the disk.

Read by Windows Server 2025, with the data that was written.
