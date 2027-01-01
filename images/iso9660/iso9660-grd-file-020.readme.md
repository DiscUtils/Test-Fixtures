# iso9660-grd-file-020

**Facts** (generated from the build log and the tally): an image.

This does not hold here: Each file section that takes at least one block (its attribute record length and data length are not both 0), its extended attribute record included, lies inside the volume and inside the image: the blocks from the Location of Extent for the attribute record length plus the data length end at or before the Volume Space Size and the end of the image (on a later session whose size counts only its own blocks, at or before the end of the image alone); the location of a section that takes no block is free (ISO9660-VAL-FILE-002).
