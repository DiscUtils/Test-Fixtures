# lvm-val-cache-chunks

**Facts** (generated from the build log and the tally): a 6 GiB image.

The limits a reader must take as they come: chunks of 32 KiB and of 1 GiB, and an origin that ends inside its last chunk. A reader that always returns whole chunks runs past the end of the volume.
