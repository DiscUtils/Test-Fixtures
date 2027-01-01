# vhd-val-parent-001

**Facts:** files `disk.vhd` (image, 2183168 bytes), `parent.vhd` (parent, 2109440 bytes). It is a disk of 8 MiB with 512-byte sectors: the content of the parent at 0+2097152; the content of the disk at 4194304+65536; zeros elsewhere.

VHD-VAL-PARENT-001: Child and parent moved together: the absolute W2ku path names nothing any more, the relative W2ru path leads to the parent beside the child. A reader that uses only the absolute path, or gives up when it fails, reports the parent as missing although it lies beside the child.

Read by Windows Server 2025, with the data that was written.
