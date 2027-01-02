# vhd-val-parent-003

**Facts:** files `child/disk.vhd` (image, 2183168 bytes), `base/parent.vhd` (parent, 2109440 bytes). It is a disk of 8 MiB with 512-byte sectors: the content of the parent at 0+2097152; the content of the disk at 4194304+65536; zeros elsewhere.

VHD-VAL-PARENT-003: W2ru holds a relative path that leaves the child's directory (..\base\parent.vhd); the parent is not beside the child. A reader that keeps only the file name and looks beside the child reports the parent as missing.

Read by Windows Server 2025, with the data that was written.
