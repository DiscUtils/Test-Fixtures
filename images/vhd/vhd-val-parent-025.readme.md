# vhd-val-parent-025

**Facts:** files `disk.vhd` (image, 2183168 bytes), `parent.vhd` (parent, 2109440 bytes). It is a disk of 8 MiB with 512-byte sectors: the content of the parent at 0+2097152; the content of the disk at 4194304+65536; zeros elsewhere.

VHD-VAL-PARENT-025: The W2ru path is stored with a closing zero character that its Platform Data Length counts. A reader that keeps the zero as part of the file name looks for a name that no file has and reports the parent as missing.

Read by Windows Server 2025, with the data that was written.
