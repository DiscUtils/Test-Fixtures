# squashfs-grd-compress-012

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 4096-byte blocks, 3 inodes, 1 fragment block, an export table.

Break of SQUASHFS-GRD-COMPRESS-012 (The decompressed size of a compressed data or fragment block is at most the block size (block_size, 4096..1048576)): bytes raw:96 789cedcbc10d80201444c156b602e3c198d8870d808218819f0017bbb710dfdc674f77576cee2aa10e25cb6757b1163492abb21ae4b31d8f2c6a99b755fe1da14fda69341a8d46a3d168341a8d46a3d168b4ffb60feeffa807; set frag:0 size=89. a stream of 4950 bytes in a block of 4096, not a stored size.
A reader with the mistake takes all that the stream gives: a and b hold what is in it.
On this image `block-any-length` (other data) of `wrongreaders.py` differs from Linux.
