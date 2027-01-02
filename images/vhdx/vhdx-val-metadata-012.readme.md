# vhdx-val-metadata-012

**Facts:** files `disk.vhdx` (image, 6291456 bytes). It is a disk of 8 MiB with 512-byte sectors: the content of the disk at 0+1048576; the content of the disk at 2097152+1048576; zeros elsewhere.

VHDX-VAL-METADATA-012: An unknown optional item has Length 0 and Offset 0: present but empty. A reader that asks every Offset to be at least 64 KiB, or every item to hold bytes, refuses a sound disk.

Read by Windows Server 2025, with the data that was written.
