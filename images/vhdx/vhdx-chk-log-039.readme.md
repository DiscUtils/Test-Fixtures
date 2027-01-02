# vhdx-chk-log-039

**Facts:** files `disk.vhdx` (image, 8388608 bytes). It is no disk that opens.

**Refused:** the open: the only entry has an unknown descriptor, so there is no valid sequence.

VHDX-CHK-LOG-039: An entry with a right checksum has a descriptor whose signature is neither zero nor desc. A reader that takes every descriptor that is not zero for a data descriptor writes a sector that no known update describes and shows wrong data.

Read by Windows Server 2025, with an error, as expected.
