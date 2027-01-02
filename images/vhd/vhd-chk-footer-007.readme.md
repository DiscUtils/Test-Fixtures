# vhd-chk-footer-007

**Facts:** files `disk.vhd` (image, 4194816 bytes). It is no disk that opens.

**Refused:** the whole disk.

VHD-CHK-FOOTER-007: A fixed disk in whose only footer one bit of Current Size changed, so that it says 1 MiB more, under the old checksum. A reader that never verifies the footer checksum shows a disk that is 1 MiB too long.

The specification says to use the copy when the footer checksum is bad; a fixed disk has none. libvhdi never verifies it; qemu and 7-Zip refuse. A reader that does not verify the checksum but compares Current Size with the length of the file refuses too, so a refusal does not prove that the checksum was verified.

Read by Windows Server 2025, with an error, as expected.
