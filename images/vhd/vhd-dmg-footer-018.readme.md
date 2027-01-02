# vhd-dmg-footer-018

**Facts:** files `disk.vhd` (image, 300 bytes). It is no disk that opens.

**Refused:** the whole disk.

VHD-DMG-FOOTER-018: The first 300 bytes of a dynamic disk, starting with the conectix cookie. Written: everything before the cut; not written: the rest of the footer copy and all behind it. A reader that seeks to file length - 512 without testing the length gets a negative or wrapped offset and crashes or reads outside the file.

Read by Windows Server 2025, with an error, as expected.
