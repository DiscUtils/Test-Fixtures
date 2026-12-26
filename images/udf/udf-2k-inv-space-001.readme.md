# udf-2k-inv-space-001

**Facts** (generated from the build log and the tally): a 8 MiB image; UDF 2.01 (minimum read 2.01, minimum write 2.01, maximum write 2.01) with 2048-byte blocks; partition maps type1; a free space bitmap.

Break of UDF-INV-SPACE-001 (The first min(8*blocksize - 192, N) bits of the space bitmap (bitmap bits 0 to N-1, the partition's first blocks, which hold the bitmap itself), N = ceil((partitionLength + 192) / (8*blocksize)) the number of bitmap blocks, are 0 (allocated)): bitmap[0] (beyond the spaceBitmapDesc fixed part of 24 bytes) of the genericDesc (the space bitmap descriptor (or unallocated space entry) of partition 0) = bitmap[0] | 0x01. The volume is the plain one of its medium and revision with this one thing wrong; checksums are right unless they are the subject. Readers differ here, and the manifest's `expect` holds the one right answer. One kind of reader counts the bitmap's own blocks as free, and gives them to a new file.
