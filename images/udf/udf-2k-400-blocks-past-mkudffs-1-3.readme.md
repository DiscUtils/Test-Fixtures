# udf-2k-400-blocks-past-mkudffs-1-3

**Facts** (generated from the build log and the tally): a 800 KiB image; UDF 2.01 (minimum read 2.01, minimum write 2.01, maximum write 2.01) with 2048-byte blocks; partition maps type1; a free space bitmap.

The same small volume from mkudffs 1.3, which put the third anchor before the first. A reader that searches forward from the usual place never sees it.
