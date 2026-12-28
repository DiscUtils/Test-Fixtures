# iso9660-inv-zisofs-003-b3

**Facts** (generated from the build log and the tally): an image.

This does not hold here: The block pointers of a zisofs file (their number set by the ZF entry's size and block size) start at the end of the pointer array, never decrease, and none is past the end of the stored file.
