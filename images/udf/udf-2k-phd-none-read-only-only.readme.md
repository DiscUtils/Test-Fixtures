# udf-2k-phd-none-read-only-only

**Facts** (generated from the build log and the tally): a 8 MiB image; UDF 2.01 (minimum read 2.01, minimum write 2.01, maximum write 2.01) with 2048-byte blocks; partition maps type1; no free space map in the partition header.

A volume whose partition names no space map of any kind: nothing says which blocks are free. The files read as ever, and the driver only refuses to write. A reader that loads the space map first may give up here.
