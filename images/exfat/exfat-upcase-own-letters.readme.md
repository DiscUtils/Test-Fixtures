# exfat-upcase-own-letters

**Facts** (generated from the build log and the tally): a 64 MiB image.

An up-case table that keeps é and É apart, and names that only case or normalisation tells apart. What a careless reader does with it: a reader folding with full Unicode or culture rules takes one file for the other; one that normalises names (NFC or NFD, when listing or looking up) shows two files with one name, loses one, or returns the content of the other. Names are compared after up-casing with the volume's table only (7.6.4, 7.7). Linux compares code points above U+FFFF exactly (linux:fs/exfat/namei.c:184). Run: Linux 7.3 (utf8) stored and opened all six, fsck.exfat -y exit 0.
