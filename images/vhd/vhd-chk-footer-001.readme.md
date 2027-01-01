# vhd-chk-footer-001

**Facts:** files `disk.vhd` (image, 4194816 bytes). It is no disk that opens.

**Refused:** the whole file as a VHD.

VHD-CHK-FOOTER-001: A file whose last 512 bytes parse as the footer of a fixed disk, with a right checksum, but have another cookie than conectix; no cookie at offset 0 or in the last 511 bytes. A reader that does not test the cookie takes the last sector of another kind of file as a footer and shows a disk with an invented size and garbage data.

Read by Windows Server 2025, with an error, as expected.
