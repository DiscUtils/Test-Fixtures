# squashfs-frag-038

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 2 inodes, 1 fragment block, an export table.

SQUASHFS-FRAG-038: Fragment table entry size word 0 or 0x01000000 (no hole meaning for a fragment block): fragment read with length 0 is refused although the same word 0 in a block list is a sparse block (field-edit of the fragment entry).
Takes a fragment block of no bytes for zeros where Linux gives an error; no reader is named: there is no data that a wrong one could give.
