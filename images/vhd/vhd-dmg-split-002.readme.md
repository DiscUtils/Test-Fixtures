# vhd-dmg-split-002

**Facts:** files `split6.vhd` (image, 2098688 bytes), `split6.v02` (extent, 2098688 bytes). It is a disk of 6154 KiB with 512-byte sectors: given bytes at 0+2095616; given bytes at 4194304+2097152; an error for every sector of 2095616+2098176; no right value, so none in the listing, for 4193792+512 (sector 8191, whose data is in the last piece while its bitmap is in the missing one); zeros elsewhere.

**Two answers are right:** the disk is refused with an error, or it reads exactly as the listing.

VHD-DMG-SPLIT-002: A dynamic disk in three pieces whose .v01 is absent, the first and last piece whole. Written: the first and last piece; not written: the middle one. A reader that puts the next piece or zeros in the place of the missing one returns wrong data without an error.

Virtual PC 2004 SP1 opens the information page and fails on conversion. Careless results on this image: .v02 joined straight behind .vhd gives sector 4093 the bytes of sector 8191, and sector 4096+s those of 8194+s (s < 4092); zero filling gives zeros where the pattern was written.

Read by Virtual PC 2004 SP1, with an error, as expected.
