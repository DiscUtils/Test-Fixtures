# reiser3-grd-xattr-011

**Facts** (generated from the build log and the tally): a 12 MiB image.

The file that holds one attribute value is 4 bytes long, shorter than its header. A reader that subtracts the 8-byte header from a shorter attribute file gets a negative or huge length; its user sees a crash or a huge allocation.
