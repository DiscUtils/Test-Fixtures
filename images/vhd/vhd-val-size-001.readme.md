# vhd-val-size-001

**Facts:** files `disk.vhd` (image, 4538368 bytes). It is a disk of 160 GiB with 512-byte sectors: the content of the disk at 0+65536; the content of the disk at 171797643264+1048576; zeros elsewhere.

VHD-VAL-SIZE-001: A footer whose cylinders x heads x sectors are fewer sectors than Current Size, as the CHS calculation rounds down. A reader that takes the disk's size from the geometry cuts off the end, so the user loses the last sectors.

Read by Windows Server 2025, with the data that was written.
