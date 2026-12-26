# udf-2k-fsd-stamp-zero

**Facts** (generated from the build log and the tally): a 8 MiB image; UDF 2.01 (minimum read 2.01, minimum write 2.01, maximum write 2.01) with 2048-byte blocks; partition maps type1; a free space bitmap.

The recording time in the file set descriptor is twelve zero bytes: month 0 and day 0, so no date. It is a value that the format reserves for a time that was not given, and nothing in a read needs it. A reader that turns it into a date at once fails before it has found the root.
