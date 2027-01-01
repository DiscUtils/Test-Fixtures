# vhd-chk-parent-009

**Facts:** files `disk.vhd` (image, 2183168 bytes), `parent.vhd` (parent, 2109440 bytes), `other.vhd` (decoy, 2100224 bytes). It is a disk of 8 MiB with 512-byte sectors: the content of the parent at 0+2097152; the content of the disk at 4194304+65536; zeros elsewhere.

VHD-CHK-PARENT-009: One locator entry has a platform code that the specification does not define, whose data is the path of another disk that is there, beside a sound W2ru entry; checksum right. A reader that refuses the whole disk for the unknown code gives nothing although the other locator leads to the parent; one that takes the entry's data for the path opens the other disk.

Read by Windows Server 2025, with the data that was written.
