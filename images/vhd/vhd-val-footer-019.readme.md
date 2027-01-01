# vhd-val-footer-019

**Facts:** files `disk.vhd` (image, 4194816 bytes). It is a disk of 4 MiB with 512-byte sectors: the content of the disk at 0+1048576; the content of the disk at 3145728+1048576; zeros elsewhere.

VHD-VAL-FOOTER-019: A fixed disk: data from offset 0, then one footer in the last 512 bytes, no cookie at offset 0. A reader that looks for the cookie only at offset 0 takes the file as raw and shows a disk 512 bytes too long with the footer as its last sector.

Read by Windows Server 2025, with the data that was written.
