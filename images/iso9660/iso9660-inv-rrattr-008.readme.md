# iso9660-inv-rrattr-008

**Facts** (generated from the build log and the tally): an image.

This does not hold here: A directory record has at most one PX and at most one PN entry, and records with the same PX file serial number (hard links, a directory's '.' record and its record in the parent) belong to one file or directory: they name the same extents and data lengths, taken over all the section records of a file (the placeholder of a relocated directory, which takes no block, excepted), and have identical PX entries, and identical TF entries where they have one.
