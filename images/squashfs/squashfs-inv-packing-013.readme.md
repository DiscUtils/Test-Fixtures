# squashfs-inv-packing-013

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 8192-byte blocks, 3 inodes, 1 fragment block, an export table.

Break of SQUASHFS-INV-PACKING-013 (A compressed data block's stream ends cleanly (stream end reached) and decompresses to exactly the expected output length (the block size for a non-final block, or the rest of the file); a valid stream that ends after fewer bytes is refused where the reader checks the length): bytes block:/f:0 78010193016cfe7468697320626c6f636b20686f6c6473206665776572206279746573207468616e207468652066696c652077616e7473206f662069742e0a7468697320626c6f636b20686f6c64732066657765722062797465732. the stream takes all of the stored bytes and holds a few hundred, not none.
A reader with the mistake gives the few hundred bytes that the block's stream holds, and zeros up to the next block.
On this image `short-block-padded` (other data) of `wrongreaders.py` differs from Linux.
