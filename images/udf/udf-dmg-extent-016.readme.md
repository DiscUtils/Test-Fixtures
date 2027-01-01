# udf-dmg-extent-016

**Facts** (generated from the build log and the tally): a 8 MiB image; UDF 2.01 (minimum read 2.01, minimum write 2.01, maximum write 2.01) with 2048-byte blocks; partition maps type1; a free space bitmap.

Linux 2.6.12 made a file longer than 1 GiB with one hole. The length of the hole ran over into the two bits that say what kind of extent it is, so the hole reads as a pointer to another list of extents, at block 0. A reader should fail the file there, and not follow the pointer or return a short file.
