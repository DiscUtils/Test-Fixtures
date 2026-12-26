# udf-512-space-unalloctable-inv-space-008

**Facts** (generated from the build log and the tally): a 8 MiB image; UDF 2.01 (minimum read 2.01, minimum write 2.01, maximum write 2.01) with 512-byte blocks; partition maps type1; a free space table.

Break of UDF-INV-SPACE-008 (The extents of an unallocated space table do not overlap each other or any allocated block, and each extent length is a multiple of the logical block size): allocDescs[1].extPosition (beyond the unallocSpaceEntry fixed part of 40 bytes) of the genericDesc (the unallocated space entry of partition 0) = extPosition of allocation descriptor 0 (offset 44). The volume is the plain one of its medium and revision with this one thing wrong; checksums are right unless they are the subject. A reader that does not check it counts the shared blocks once, and gives another number of free blocks.
