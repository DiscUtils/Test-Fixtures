# iso9660-inv-zisofs-004-b2

**Facts** (generated from the build log and the tally): an image.

This does not hold here: Each stored block of non-zero length of a zisofs file compressed with zlib ('pz' or 'PZ') is a zlib stream, as compress2() writes it, that inflates to exactly the block size (the last block: to the rest of the uncompressed size) and ends in the Adler-32 of those bytes.
