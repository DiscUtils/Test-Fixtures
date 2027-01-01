# iso9660-dmg-vd-032

**Facts** (generated from the build log and the tally): a 1 MiB image.

A cut-off image file (cause c): xorriso's disc ends at 1 MiB, inside /B.BIN, while the volume space size still counts the rest. It is there for the reader that pads a short image with zeros; the right answer is an error for the missing bytes and everything before the cut. Linux in the VM read zeros there, the three outside readers report the short image.
