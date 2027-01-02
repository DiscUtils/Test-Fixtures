# vhd-val-bat-015

**Facts:** files `disk.vhd` (image, 1576960 bytes). It is a disk of 4 MiB with 512-byte sectors: the content of the disk at 0+524288; the content of the disk at 1048576+262144; the content of the disk at 3670016+524288; zeros elsewhere.

VHD-VAL-BAT-015: A dynamic disk with 512 KiB blocks, whose 128-byte bitmap is padded to one sector. A reader that takes every block as 2 MiB, or the bitmap as 128 bytes long, returns the data of other blocks or shifted data.

Read by Windows Server 2025, with the data that was written.
