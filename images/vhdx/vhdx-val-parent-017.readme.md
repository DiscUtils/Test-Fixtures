# vhdx-val-parent-017

**Facts:** files `disk.vhdx` (image, 5242880 bytes), `parent.vhdx` (decoy, 6291456 bytes). It is a disk of 8 MiB with 512-byte sectors: the content of the disk at 5242880+1048576; zeros elsewhere.

VHDX-VAL-PARENT-017: A dynamic disk whose File Parameters have HasParent clear still carries a parent locator item. A reader that goes by the presence of the locator takes the disk for a child: it asks for a parent or shows the parent's data in blocks that read as zeros.

Read by Windows Server 2025, with the data that was written.
