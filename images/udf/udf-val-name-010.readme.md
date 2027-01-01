# udf-val-name-010

**Facts** (generated from the build log and the tally): a 8 MiB image; UDF 2.01 (minimum read 2.01, minimum write 2.01, maximum write 2.01) with 2048-byte blocks; partition maps type1; a free space bitmap.

The names of the volume and of the logical volume are stored as 16-bit characters. The length byte counts bytes, with the one that names the form, so it is odd. A reader that counts characters shows half the name.
