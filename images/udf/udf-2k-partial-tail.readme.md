# udf-2k-partial-tail

**Facts** (generated from the build log and the tally): a 8193 KiB image; UDF 2.01 (minimum read 2.01, minimum write 2.01, maximum write 2.01) with 2048-byte blocks; partition maps type1; a free space bitmap.

The disk does not end at a block boundary. A reader that finds the last block by dividing must round down, or it looks for the anchor in the wrong place.
