# vhd-dmg-footer-010

**Facts:** files `disk.vhd` (image, 4197888 bytes). It is a disk of 8 MiB with 512-byte sectors: the content of the disk at 0+2097152; the content of the disk at 6291456+1048576; zeros elsewhere.

VHD-DMG-FOOTER-010: A dynamic disk after a size change stopped between the two footer writes: the end footer has the new Current Size and geometry, the copy at 0 still the old ones, both checksums right. Written: the end footer; not written: the copy. A reader that takes the copy at 0 without comparing shows the old, smaller size and hides the end of the disk although the end footer is the primary one.

Read by Windows Server 2025, with the data that was written.
