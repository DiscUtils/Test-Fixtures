# squashfs-comp-032

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, xz, 4096-byte blocks, 201 inodes, 1 fragment block, an export table.

SQUASHFS-COMP-032: xz options block with dictionary_size 4096 at block size 4096 while the metadata streams declare a dictionary of 8192 (mksquashfs -b 4096 -comp xz -Xbcj x86).
Streams that ask for a larger dictionary than the options say: Linux refuses; no reader is named.
