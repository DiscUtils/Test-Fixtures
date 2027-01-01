# squashfs-grd-frag-011

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 3 inodes, 1 fragment block, an export table.

Break of SQUASHFS-GRD-FRAG-011 (A stored block (metadata, data, fragment or table block) ends at or before bytes_used and inside the file): pad 4d61726b; set frag:0 start_block=pos:meta:id:0. The block begins inside the volume and ends outside.
A reader with the mistake reads the fragment block that ends behind bytes_used: tables and markers for the files' data.
On this image `used-ignored` (other data) of `wrongreaders.py` differs from Linux.
