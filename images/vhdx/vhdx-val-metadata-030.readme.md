# vhdx-val-metadata-030

**Facts:** files `disk.vhdx` (image, 6291456 bytes). It is a disk of 8 MiB with 512-byte sectors: the content of the disk at 0+1048576; the content of the disk at 2097152+1048576; zeros elsewhere.

VHDX-VAL-METADATA-030: The table entry of the physical sector size has IsRequired clear. A reader that compares the flags of a known item with the ones that the text gives refuses a sound disk.

Read by Windows Server 2025, with the data that was written.
