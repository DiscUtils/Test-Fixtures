# vhdx-chk-log-038

**Facts:** files `disk.vhdx` (image, 8388608 bytes). It is no disk that opens.

**Refused:** the open: the only entry is invalid, so there is no valid sequence.

VHDX-CHK-LOG-038: The only pending entry has a wrong stored CRC-32C while its header, descriptors and data sectors, sequence halves included, are sound. A reader that does not compute the checksum replays an entry it has not verified, without a sign of it, and shows other data than a strict reader, which finds no valid sequence.

Read by Windows Server 2025, with an error, as expected.
