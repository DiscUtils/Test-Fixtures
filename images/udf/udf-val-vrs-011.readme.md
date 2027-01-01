# udf-val-vrs-011

**Facts** (generated from the build log and the tally): a 16 MiB image; UDF 2.01 (minimum read 2.01, minimum write 2.01, maximum write 2.01) with 4096-byte blocks; partition maps type1; a free space bitmap.

A volume that covers the whole disk, with a partition table in front of it that says so in sectors of 4096 bytes. A reader that counts them as 512 bytes cuts the volume short.
