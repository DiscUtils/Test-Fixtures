# udf-2k-cdrw-2

**Facts** (generated from the build log and the tally): a 8 MiB image; UDF 2.01 (minimum read 2.01, minimum write 2.01, maximum write 2.01) with 2048-byte blocks; partition maps sparable; a free space bitmap.

A rewritable disc of the newest revision that mkudffs writes for it, so the partition map carries that revision in its identifier. A reader that checks the identifier too strictly refuses it.
