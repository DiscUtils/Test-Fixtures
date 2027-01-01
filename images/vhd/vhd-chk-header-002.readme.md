# vhd-chk-header-002

**Facts:** files `disk.vhd` (image, 6295552 bytes). It is no disk that opens.

**Refused:** the whole disk.

VHD-CHK-HEADER-002: One bit of the dynamic header's Table Offset changed, from 1536 to 1024, under the old checksum. A reader that does not verify the header checksum takes other bytes of the file for the block table and shows wrong data or errors without a reason.

Read by Windows Server 2025, with an error, as expected.
