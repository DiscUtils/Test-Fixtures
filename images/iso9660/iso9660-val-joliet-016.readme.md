# iso9660-val-joliet-016

**Facts** (generated from the build log and the tally): an image.

Joliet names are pairs of bytes, so an odd length is a mistake of the writer. The whole characters before the odd byte are still a good name, and the system and most tools show just those. The disc catches a reader that reads one byte too far or gives the file up.
