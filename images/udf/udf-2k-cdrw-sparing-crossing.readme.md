# udf-2k-cdrw-sparing-crossing

**Facts** (generated from the build log and the tally): a 8 MiB image; UDF 2.01 (minimum read 2.01, minimum write 2.01, maximum write 2.01) with 2048-byte blocks; partition maps sparable; a free space bitmap.

One file of 256 KiB in a single extent that starts in the middle of a moved packet and runs through ordinary and moved packets into the middle of another one. A reader must look up every block of the extent in the sparing table. One that reads on from the first block, or looks up only the first packet, returns wrong contents without noticing.
