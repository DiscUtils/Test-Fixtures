# partitions-val-apm-006

**Facts** (generated from the build log and the tally): a 64 MiB image.

A map of more than 256 entries (a large map partition; Inside Macintosh sets no limit, pdisk can size the map). What a careless reader does with it: caps the entry count at a fixed array size: returns no partitions or silently only the first 256. On this image a cap of 256 loses entries 257 to 300.

Linux: refuses the map. Linux takes no map of 256 entries or more; the format has no such limit. The right list was read from this disk by grub, disktype, file.
