# vhd-chk-footer-006

**Facts:** files `disk.vhd` (image, 6295552 bytes). It is no disk that opens.

**Refused:** the whole disk.

VHD-CHK-FOOTER-006: A disk laid out as dynamic and sound in all else, whose Disk Type is an undefined value such as 7 in both footers, right checksums. A reader that lets an unknown type fall through to its fixed or dynamic path shows headers and BAT as disk data, or guesses a layout, instead of saying that the type is unknown.

Read by Windows Server 2025, with an error, as expected.
