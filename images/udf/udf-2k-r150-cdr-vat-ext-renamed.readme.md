# udf-2k-r150-cdr-vat-ext-renamed

**Facts** (generated from the build log and the tally): a 4 MiB image; UDF 1.50 (minimum read 1.50, minimum write 1.50, maximum write 1.50) with 2048-byte blocks; partition maps type1, virtual (the file set on the virtual one); no free space map in the partition header.

A write-once disc that was given another name after its descriptors were burnt. Only an attribute of its table has the new name and the current counts, so a reader that looks at the descriptors alone reports old ones. Attributes of other implementation uses lie beside it in the same space, one of them before it, which carry text that is not the name.
