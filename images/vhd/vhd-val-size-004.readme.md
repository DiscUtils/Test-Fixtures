# vhd-val-size-004

**Facts:** files `disk.vhd` (image, 4210688 bytes). It is a disk of 16 MiB with 512-byte sectors: the content of the disk at 6291456+2097152; the content of the disk at 14680064+2097152; zeros elsewhere.

VHD-VAL-SIZE-004: A disk that was grown: Current Size is larger than Original Size. A reader that takes the size from Original Size shows the old size and hides the new end of the disk.

Read by Windows Server 2025, with the data that was written.
