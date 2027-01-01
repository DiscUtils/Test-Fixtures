# partitions-val-apm-free-between

**Facts** (generated from the build log and the tally): a 64 MiB image.

Entries of type Apple_Free (also Apple_Scratch, Apple_Extra, Apple_Void, also written as filler) between and after data partitions, listed with their place as number; also counted unused slots of start 0 and length 0 (Apple_Free, as FreeBSD gpart writes them). What a careless reader does with it: drops free entries and numbers the rest consecutively: returns a list without them and wrong numbers for every partition behind a free entry. On this image it gives data1 number 2 (right: 3) and data2 number 3 (right: 5). Linux lists every entry whatever its type (rules.md section 7 counts them as entries).

The right list was read from this disk by Linux and by libblkid, grub, 7zip, sleuthkit, disktype, file.
