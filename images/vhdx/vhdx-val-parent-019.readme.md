# vhdx-val-parent-019

**Facts:** files `disk.vhdx` (image, 5242880 bytes), `parent.vhdx` (parent, 6291456 bytes). It is a disk of 8 MiB with 512-byte sectors: the content of the parent at 0+1048576; the content of the parent at 3145728+1048576; the content of the disk at 5242880+65536; zeros elsewhere.

VHDX-VAL-PARENT-019: The value of parent_linkage is written with capital hexadecimal letters. A reader that compares the identifier as text in small letters refuses the right parent.

Read by Windows Server 2025, with the data that was written.
