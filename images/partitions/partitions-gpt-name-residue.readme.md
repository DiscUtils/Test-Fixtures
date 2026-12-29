# partitions-gpt-name-residue

**Facts** (generated from the build log and the tally): a 64 MiB image.

A name with non-zero units left after the first zero unit (a shorter name written over a longer one only up to its terminator, as parted does on rename). What a careless reader does with it: decodes all 72 bytes (or strips only trailing zeros) and returns `ab`, a NUL and the old tail `goldname`. Linux ends the name at the first zero and returns `ab`. The route is from the traced code, not run (unobserved). The specification's null-terminated string (uefi-spec:uefi-2.11.txt:12782) says nothing about bytes behind the terminator.

The right list was read from this disk by Linux and by libblkid, libfdisk, gptfdisk, parted, grub, 7zip, sleuthkit, disktype.
