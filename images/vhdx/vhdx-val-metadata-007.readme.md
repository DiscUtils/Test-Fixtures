# vhdx-val-metadata-007

**Facts:** files `disk.vhdx` (image, 6291456 bytes). It is a disk of 8 MiB with 512-byte sectors: the content of the disk at 0+1048576; the content of the disk at 2097152+1048576; zeros elsewhere.

VHDX-VAL-METADATA-007: One entry has an unknown ItemID and IsRequired clear. A reader that refuses every item it does not know makes a sound disk unreadable.

Read by Windows Server 2025, with the data that was written.
