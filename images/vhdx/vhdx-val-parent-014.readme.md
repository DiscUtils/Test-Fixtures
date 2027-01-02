# vhdx-val-parent-014

**Facts:** files `disk.vhdx` (image, 7340032 bytes), `parent.vhdx` (parent, 71303168 bytes). It is a disk of 64 MiB with 512-byte sectors: the content of the parent at 0+2097152; the content of the parent at 41943040+1048576; the content of the disk at 42991616+65536; the content of the parent at 43057152+983040; the content of the disk at 62914560+1048576; zeros elsewhere.

VHDX-VAL-PARENT-014: Parent and child with different block sizes (child 1 MiB, parent 32 MiB) and the same logical sector size. A reader that finds the parent's block with the child's block size reads another block; its user sees other data in place of the parent's.

Read by Windows Server 2025, with the data that was written.
