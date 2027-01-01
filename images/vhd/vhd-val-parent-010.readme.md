# vhd-val-parent-010

**Facts:** files `child/disk.vhd` (image, 2183168 bytes), `base/parent.vhd` (parent, 2109440 bytes). It is a disk of 8 MiB with 512-byte sectors: the content of the parent at 0+2097152; the content of the disk at 4194304+65536; zeros elsewhere.

VHD-VAL-PARENT-010: Entry 0 has code 0 and is all zero; entry 1 is the only used one and leads to a parent in another directory. A reader that stops at the first empty entry misses the locator behind it and reports the parent as missing.

Read by Windows Server 2025, with the data that was written.
