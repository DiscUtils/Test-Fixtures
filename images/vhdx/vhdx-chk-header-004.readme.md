# vhdx-chk-header-004

**Facts:** files `disk.vhdx` (image, 8388608 bytes). It is a disk of 8 MiB with 512-byte sectors: the content of the disk at 0+3145728; the content of the disk at 7340032+1048576; zeros elsewhere.

VHDX-CHK-HEADER-004: The header with the larger SequenceNumber has the right signature and plausible fields but a wrong CRC-32C; its log fields differ from those of the sound older header. A reader that does not verify the header checksum takes the header that the format rules out and shows the disk in the state that it names.

Read by Windows Server 2025, with the data that was written.
