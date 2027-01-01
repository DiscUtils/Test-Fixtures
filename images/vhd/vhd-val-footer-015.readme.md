# vhd-val-footer-015

**Facts:** files `disk.vhd` (image, 4194816 bytes). It is a disk of 4 MiB with 512-byte sectors: given bytes at 0+512; the content of the disk at 512+4193792.

VHD-VAL-FOOTER-015: A fixed disk whose first data sector starts with the bytes vhdxfile and no further VHDX structure; its own footer stands at the end. A reader that tests for VHDX at offset 0 before it looks at the end footer opens the disk as a broken VHDX and refuses it.

Read by Windows Server 2025, with the data that was written.
