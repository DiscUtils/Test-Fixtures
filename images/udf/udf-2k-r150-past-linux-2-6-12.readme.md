# udf-2k-r150-past-linux-2-6-12

**Facts** (generated from the build log and the tally): a 8 MiB image; UDF 1.50 (minimum read 1.50, minimum write 1.50, maximum write 2.01) with 2048-byte blocks; partition maps type1; a free space bitmap.

A file written by an early Linux driver, which left the checkpoint number at zero. The standard starts at one, so a strict reader may complain.
