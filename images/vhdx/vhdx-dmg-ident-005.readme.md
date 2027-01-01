# vhdx-dmg-ident-005

**Facts:** files `disk.vhdx` (image, 67584 bytes). It is no disk that opens.

**Refused:** the whole disk: neither header is whole and there is no region table.

VHDX-DMG-IDENT-005: The file ends inside the first 1 MiB, after the identifier and before both headers and both region tables are whole; everything before the cut is sound. A reader that does not notice a short read uses unfilled buffers as header or region table and crashes or shows an invented disk.

Read by Windows Server 2025, with an error, as expected.
