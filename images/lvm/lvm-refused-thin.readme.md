# lvm-refused-thin

**Facts** (generated from the build log and the tally): a 100 MiB image.

The text and the pool's superblock name different chunk sizes. The kernel refuses the pool; a reader that takes the text's size finds the data in the wrong places.
