# udf-val-block-008

**Facts** (generated from the build log and the tally): a 2097160 MiB image; UDF 2.01 (minimum read 2.01, minimum write 2.01, maximum write 2.01) with 2048-byte blocks; partition maps type1; a free space bitmap.

The disk is 2 TiB and 8 MiB long, sparse, and its partition starts at block 0x40000101, behind the first 2 TiB, so that a block's sector number of 512 bytes and its byte offset do not fit in 32 bits (case UDF-VAL-BLOCK-008). The blocks where a 32-bit place lands, from block 257 on, hold an old copy of the volume in which the file is named other and begins with other text. A reader that computes places in 32 bits reads that tree without an error; a right reader, as Linux, shows subject.
