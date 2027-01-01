# vhd-val-parent-005

**Facts:** files `disk.vhd` (image, 2183168 bytes), `grund-éàü-ЖΩ.vhd` (parent, 2109440 bytes). It is a disk of 8 MiB with 512-byte sectors: the content of the parent at 0+2097152; the content of the disk at 4194304+65536; zeros elsewhere.

VHD-VAL-PARENT-005: Parent Unicode Name in UTF-16BE, W2ku and W2ru data in UTF-16LE; the file name has non-ASCII letters of the basic plane. A reader that uses one byte order for both decodes a garbled path and reports the parent as missing.

Read by Windows Server 2025, with the data that was written.
