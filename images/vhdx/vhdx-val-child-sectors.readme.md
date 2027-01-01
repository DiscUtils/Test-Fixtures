# vhdx-val-child-sectors

**Facts:** files `disk.vhdx` (image, 8388608 bytes), `parent.vhdx` (parent, 10485760 bytes). It is a disk of 8 MiB with 512-byte sectors: 1026 stretches of content, the content of the disk and the content of the parent; zeros elsewhere.

VHDX-VAL-BAT-007: Differencing disk with a PARTIALLY_PRESENT block that mixes child and parent sectors, its sector bitmap block present. A reader that treats the block as whole shows unwritten bytes of the child's file where the parent's sectors are due.

VHDX-VAL-BITMAP-001: A PARTIALLY_PRESENT block whose bitmap bytes are not symmetric, for example sector 0 present and sector 7 absent; child and parent data differ. A reader that takes the most significant bit first mixes sectors of child and parent within each eight.

VHDX-VAL-BITMAP-002: A PARTIALLY_PRESENT block that is not the first of its chunk, while the bits of the first block differ. A reader that starts at the head of the bitmap block for every payload block takes the bits of another block and returns sectors from the wrong disk.

Read by Windows Server 2025, with the data that was written.
