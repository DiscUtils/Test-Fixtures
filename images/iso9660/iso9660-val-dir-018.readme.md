# iso9660-val-dir-018

**Facts** (generated from the build log and the tally): an image.

A plain disc with one file and the folder /EMPTY, whose length is 0: it has no records at all, not even '.' and '..'. There is one way to read it, a folder with nothing in it, and Linux, Windows, bsdtar, 7zip and xorriso do. A reader that wants the two records refuses the disc, and its user loses /A.TXT for a folder that holds nothing.
