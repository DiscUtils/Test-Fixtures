# fat-val-16-attributes

**Facts** (generated from the build log and the tally): a 16 MiB image.

Every attribute bit, alone and together, and byte 12 of an entry, on a FAT16 volume that Linux wrote; the values that Linux does not write are edited in. What a careless reader does with it: takes an entry whose attribute byte is 0 for an unused one; takes bit 0 for hidden and bit 1 for read-only; does not list hidden and system entries.
