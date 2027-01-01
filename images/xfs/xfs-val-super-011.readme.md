# xfs-val-super-011

**Facts** (generated from the build log and the tally): a 1 GiB image; XFS version 5 with 65536-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, nrext64, parent, projid32, reflink, rmapbt, spinodes; an internal log of 2048 blocks, clean.

Blocks are 64 KiB, mounted with user quota. A file has data with a hole, three attributes in a leaf block and a 65536-byte attribute value in two remote blocks; a second file has a value of 65480 bytes, which fills one block behind its header; a folder of long names is in block form.

A reader that reads only the first block of a value cuts the longer one short, and one that keeps the block's header in the value gives wrong bytes.
