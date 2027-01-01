# vhdx-val-parent-020

**Facts:** files `disk.vhdx` (image, 5242880 bytes), `parent.vhdx` (parent, 6291456 bytes). It is a disk of 10 MiB with 512-byte sectors: the content of the parent at 0+1048576; the content of the disk at 5242880+65536; the content of the parent at 7340032+1048576; zeros elsewhere.

VHDX-VAL-PARENT-020: A child that was grown past its parent's end: the blocks behind that end are in state 1 (undefined). A reader that asks the parent for every sector the child does not hold reads past the parent's end and gives an error, or refuses a chain of two sizes.

Read by Windows Server 2025, with the data that was written.
