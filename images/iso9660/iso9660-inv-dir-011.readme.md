# iso9660-inv-dir-011

**Facts** (generated from the build log and the tally): an image.

This does not hold here: The records of a directory are in the order of ECMA-119 10.3: by file name and then extension ascending, then version descending, then the associated file first, then file sections in order. Excepted: the records of relocated directories (with RE), which xorriso puts behind the other records of the relocation directory whatever their names.
