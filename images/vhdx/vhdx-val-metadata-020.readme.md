# vhdx-val-metadata-020

**Facts:** files `disk.vhdx` (image, 155189248 bytes). It is a disk of 64 TiB with 512-byte sectors: the content of the disk at 0+65536; the content of the disk at 5368709120+65536; the content of the disk at 3298534883328+65536; the content of the disk at 70368744112128+65536; zeros elsewhere.

VHDX-VAL-METADATA-020: A sparse disk of more than 2 TiB with data behind 4 GiB and behind 2 TiB. A reader that holds the size or the sector number in 32 bits shows a disk cut short or returns the data of another place.

Read by Windows Server 2025, with the data that was written.
