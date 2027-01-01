# iso9660-val-joliet-017

**Facts** (generated from the build log and the tally): an image.

The Joliet descriptor repeats the block size of the primary one, here with another value. Linux and xorriso take the size from the primary descriptor and read the disc. A reader that takes it from the Joliet descriptor looks for every folder and file in a wrong place.
