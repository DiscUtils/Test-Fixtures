# squashfs-frag-043

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 2 inodes, 1 fragment block.

SQUASHFS-FRAG-043: Fragment table entry with start 0 and size word 0, referred to by an all-zero file: the fragment block was dropped as sparse (gensquashfs sort file flag nosparse).
A file of zeros whose fragment block was left out: its content is missing, so reading it is an error, and zeros are the mistake.
