# fat-chk-boot-059

**Facts** (generated from the build log and the tally): a 16 MiB image.

A boot sector without 55 AA at its end. What a careless reader does with it: for want of 55 AA drops the BPB of the 16 MiB FAT16 volume and takes a default floppy BPB (needs-55aa: wrong or no files), or refuses the volume, which is allowed.
