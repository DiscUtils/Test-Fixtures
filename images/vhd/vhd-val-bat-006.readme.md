# vhd-val-bat-006

**Facts:** files `disk.vhd` (image, 4297065472 bytes). It is a disk of 8 MiB with 512-byte sectors: the content of the disk at 0+3145728; the content of the disk at 6291456+2097152; zeros elsewhere.

VHD-VAL-BAT-006: An allocated block whose entry is 0x800000 or more, so that its byte position needs more than 32 bits. A reader that multiplies the entry by 512 in 32 bits wraps and returns the data of a place at the start of the file.

Read by Windows Server 2025, with the data that was written.
