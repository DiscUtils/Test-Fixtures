# udf-512-inv-anchor-017

**Facts** (generated from the build log and the tally): a 2199023256064 bytes image; UDF 2.01 (minimum read 2.01, minimum write 2.01, maximum write 2.01) with 512-byte blocks; partition maps type1; a free space bitmap.

Break of UDF-INV-ANCHOR-017 (The block count of the volume fits in 32 bits (at most 2^32 - 1 logical sectors)): all 512 bytes, zero, of the sector 4294967296 of the volume = 00 * 512. The volume is the plain one of its medium and revision with this one thing wrong; checksums are right unless they are the subject. A reader that does not check it keeps the number of sectors in 32 bits, takes the disk for one of a single sector and finds no volume; or walks the whole 2 TiB of zeros.
