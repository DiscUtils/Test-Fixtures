# vhd-val-footer-014

**Facts:** files `disk.vhd` (image, 4194816 bytes). It is a disk of 4 MiB with 512-byte sectors: given bytes at 0+2560; the content of the disk at 2560+4191744.

VHD-VAL-FOOTER-014: A fixed disk whose first data sector is a sound conectix footer of another disk, as when a dynamic VHD is stored raw on it; its own footer stands at the end. A reader that probes offset 0 first takes payload for the disk's own footer and refuses the disk or shows the inner one.

Read by Windows Server 2025, with the data that was written.
