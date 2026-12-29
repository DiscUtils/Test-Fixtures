# partitions-apm-text-32

**Facts** (generated from the build log and the tally): a 64 MiB image.

A name or type string that fills all 32 bytes with no terminating NUL, and in the next entry a name that ends in spaces before its NUL. What a careless reader does with it: reads on into the next field: returns entry 2's name as the 64 characters 'ABCDEFGHIJKLMNOPQRSTUVWXYZ012345Custom_Type_ABCDEFGHIJKLMNOPQRST'. The type does not run on in this build, because pmLgDataStart (byte 80) is 0 and ends the string; a type would run into the data fields only with a non-zero first byte there.

Linux: /3 without the two spaces at the end of its name. Libblkid cuts them off; the kernel says no name of an Apple map. The right list was read from this disk by Linux and by grub, 7zip, disktype.
