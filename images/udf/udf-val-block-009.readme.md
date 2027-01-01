# udf-val-block-009

**Facts** (generated from the build log and the tally): a 8193 KiB image; UDF 2.01 (minimum read 2.01, minimum write 2.01, maximum write 2.01) with 2048-byte blocks; partition maps type1; a free space bitmap.

UDF-VAL-BLOCK-009: the image ends in a partial block of 1024 bytes and the anchor at block 256 is gone, so a reader must find the anchors at 3839 and 4095 from the number of whole blocks. A reader that rounds the size up looks at the cut-off block 4096 and refuses.
