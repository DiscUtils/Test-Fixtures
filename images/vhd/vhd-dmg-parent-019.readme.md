# vhd-dmg-parent-019

**Facts:** files `disk.vhd` (image, 5120 bytes), `parent.vhd` (parent, 2100224 bytes), `second.vhd` (decoy, 2100224 bytes). It is a disk of 8 MiB with 512-byte sectors: the content of the parent at 0+2097152; zeros elsewhere.

VHD-DMG-PARENT-019: vhd-util modify -p stopped after the first locator area: that path (MacX) leads to the new parent; the later locators, the parent name, Parent Unique ID and the whole header are old. Written: the first path; not written: the rest. A reader that takes the file by the first path without comparing the ids opens the new parent for the old child and returns wrong data without an error.

Read by Windows Server 2025, with the data that was written.
