# fat-16-label-over-info-field

**Facts** (generated from the build log and the tally): a 16 MiB image.

FAT16: at the bytes where FAT32 names the FSInfo sector stands the text of the label. What a careless reader does with it: looks for FSInfo on FAT12/16 too, in the sector that byte 48 names, and refuses the volume without one.
