# vhdx-chk-region-003

**Facts:** files `disk.vhdx` (image, 6291456 bytes). It is no disk that opens.

**Refused:** the whole disk.

VHDX-CHK-REGION-003: In both region tables one bit of the BAT's FileOffset changed, from 3 to 2 MiB, under the old CRC-32C. A reader that does not verify the checksum takes the metadata region for the block table and shows wrong data.

Read by Windows Server 2025, with an error, as expected.
