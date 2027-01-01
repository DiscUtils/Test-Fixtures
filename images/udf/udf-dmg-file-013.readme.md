# udf-dmg-file-013

**Facts** (generated from the build log and the tally): a 8 MiB image; UDF 1.50 (minimum read 1.50, minimum write 1.50, maximum write 2.01) with 2048-byte blocks; partition maps type1; a free space bitmap.

A file had two names. The entry of the second one is marked deleted, but the count in the file entry was not lowered, as when the power goes between the two writes of a removal. The file is whole under its first name. A reader that compares the count with the names it finds has to go on all the same.
