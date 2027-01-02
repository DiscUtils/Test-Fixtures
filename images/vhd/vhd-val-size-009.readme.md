# vhd-val-size-009

**Facts:** files `disk.vhd` (image, 6320128 bytes). It is a disk of 5 GiB with 512-byte sectors: the content of the disk at 0+65536; the content of the disk at 1073741824+65536; the content of the disk at 5367660544+1048576; zeros elsewhere.

VHD-VAL-SIZE-009: A sparse dynamic disk of 5 GiB with data near its start and its end. A reader that holds the size or the byte offset in 32 bits shows a disk of 1 GiB, or returns the data of a low offset for a high one.

Read by Windows Server 2025, with the data that was written.
