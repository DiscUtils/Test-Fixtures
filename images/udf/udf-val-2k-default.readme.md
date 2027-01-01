# udf-val-2k-default

**Facts** (generated from the build log and the tally): a 8 MiB image; UDF 2.01 (minimum read 2.01, minimum write 2.01, maximum write 2.01) with 2048-byte blocks; partition maps type1; a free space bitmap.

The base fixture: what the Linux driver writes on a volume that mkudffs formats for a hard disk. It holds the ordinary files, directories, links, devices and names, and data in all three places the driver uses: in the entry itself, and behind short and long allocation descriptors. A reader that opens this image handles the common form of UDF; the other fixtures vary the volume or hold what this driver does not write. It also has names that a careless reader takes for one: the same letter composed and decomposed, and names that differ only by a period or a space at the end.
