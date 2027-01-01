# vhdx-chk-metadata-006

**Facts:** files `disk.vhdx` (image, 6291456 bytes). It is no disk that opens.

**Refused:** the open of the disk.

VHDX-CHK-METADATA-006: One entry has an ItemID that no version defines, IsUser clear and IsRequired set; the rest of the table is right. A reader that ignores the flag opens a disk that it cannot interpret and shows data that may be wrong, without an error.

Read by Windows Server 2025, with an error, as expected.
