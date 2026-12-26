# udf-2k-cdrw-volume-edit-6

**Facts** (generated from the build log and the tally): a 8 MiB image; UDF 2.01 (minimum read 2.01, minimum write 2.01, maximum write 2.01) with 2048-byte blocks; partition maps sparable; a free space bitmap.

The two sparing tables name different spare packets for the same place. The second has the higher number and names the newer text. Linux takes the first one and shows the older text. The right answer is the newer one: the number goes up with each update of the table, so the lower one is out of date.
