# iso9660-grd-susp-030

**Facts** (generated from the build log and the tally): an image.

The CE entry of the file with the 200-letter name has the right block and offset and a length of 4294967295 bytes in both byte orders, so that a reader adding offset and length in 32 bits wraps or allocates 4 GiB. It exists because the sibling disc iso9660-grd-susp-024 puts the block itself past the volume and tests no length bound.
