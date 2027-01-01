# vhdx-val-parent-012

**Facts:** files `disk.vhdx` (image, 7340032 bytes), `middle.vhdx` (parent, 7340032 bytes), `base.vhdx` (parent, 7340032 bytes). It is a disk of 8 MiB with 512-byte sectors: the content of the base at 0+1048576; the content of the middle disk at 1048576+262144; the content of the disk at 1310720+524288; the content of the base at 1835008+1310720; the content of the middle disk at 4194304+1048576; the content of the disk at 6291456+1048576; zeros elsewhere.

VHDX-VAL-PARENT-012: Child, middle and base disks; a block that is not present in the first two comes from the base. A reader that looks only one level up takes the middle disk's absent block for zeros; its user sees zeros in place of the base's data.

Read by Windows Server 2025, with the data that was written.
