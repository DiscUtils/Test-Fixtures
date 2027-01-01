# vhdx-val-parent-008

**Facts:** files `disk.vhdx` (image, 5242880 bytes), `parent.vhdx` (parent, 6291456 bytes). It is a disk of 8 MiB with 512-byte sectors: the content of the parent at 0+1048576; the content of the parent at 3145728+1048576; the content of the disk at 5242880+65536; zeros elsewhere.

VHDX-VAL-PARENT-008: A parent whose FileWriteGuid is new while its DataWriteGuid still equals the child's parent_linkage. A reader that compares FileWriteGuid with the linkage refuses the parent; its user sees a needless refusal of a sound chain.

Read by Windows Server 2025, with the data that was written.
