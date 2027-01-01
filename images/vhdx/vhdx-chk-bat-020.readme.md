# vhdx-chk-bat-020

**Facts:** files `disk.vhdx` (image, 6291456 bytes). It is a disk of 8 MiB with 512-byte sectors: the content of the disk at 0+1048576; an error for every sector of 2097152+1048576; zeros elsewhere.

**Two answers are right:** the disk is refused with an error, or it reads exactly as the listing.

VHDX-CHK-BAT-020: Payload entry in the reserved state 4, everything else sound. A reader that does not test the state for reserved values hands out zeros or file bytes for a block whose meaning is unknown, and its user sees made-up content without a report.

Read by Windows Server 2025, with an error, as expected.
