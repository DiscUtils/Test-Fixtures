# vhd-chk-header-001

**Facts:** files `disk.vhd` (image, 6295552 bytes). It is no disk that opens.

**Refused:** the open of the disk.

VHD-CHK-HEADER-001: Dynamic header with Header Version 0x00020000 instead of 0x00010000, header checksum right, all else sound. A reader that ignores the version reads a layout it does not know as version 1 and shows its data without a word.

Read by Windows Server 2025, with an error, as expected.
