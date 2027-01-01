# vhdx-val-metadata-008

**Facts:** files `disk.vhdx` (image, 6291456 bytes). It is a disk of 8 MiB with 512-byte sectors: the content of the disk at 0+1048576; the content of the disk at 2097152+1048576; zeros elsewhere.

VHDX-VAL-METADATA-008: An entry with IsUser set carries the GUID of Virtual Disk Size and another value, beside the system item. A reader that matches the GUID alone takes the user's value for the size of the disk, or refuses a duplicate that is none.

Read by Windows Server 2025, with the data that was written.
