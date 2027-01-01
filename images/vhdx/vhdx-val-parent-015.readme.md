# vhdx-val-parent-015

**Facts:** files `disk.vhdx` (image, 7340032 bytes), `parent.vhdx` (parent, 7340032 bytes). It is a disk of 7936 KiB with 512-byte sectors: the content of the parent at 0+1048576; the content of the disk at 3145728+1048576; the content of the parent at 7340032+524288; the content of the disk at 7864320+4096; the content of the parent at 7868416+258048; zeros elsewhere.

VHDX-VAL-PARENT-015: A child whose virtual size is smaller than its parent's, which holds data behind the child's end. A reader that takes the size from the parent shows a larger disk; its user sees sectors that the child's disk no longer has.

Read by Windows Server 2025, with the data that was written.
