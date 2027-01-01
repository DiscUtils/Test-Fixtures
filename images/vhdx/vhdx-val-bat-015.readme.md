# vhdx-val-bat-015

**Facts:** files `disk.vhdx` (image, 4304404480 bytes). It is a disk of 8 MiB with 512-byte sectors: the content of the disk at 0+1048576; the content of the disk at 2097152+1048576; zeros elsewhere.

VHDX-VAL-BAT-015: Payload block at a file offset beyond 4 GiB. A reader that keeps the block's offset in 32 bits reads another place in the file and returns wrong data.

Read by Windows Server 2025, with the data that was written.
