# udf-2k-cdr-vat-read-only-only-4

**Facts** (generated from the build log and the tally): a 8 MiB image; UDF 2.01 (minimum read 2.01, minimum write 2.01, maximum write 2.01) with 2048-byte blocks; partition maps type1, virtual (the file set on the virtual one); no free space map in the partition header.

The header of the allocation table gives a volume name, file and directory counts and revisions that differ from those of the volume and integrity descriptors. The header's values are the right ones; Linux shows the descriptors'. A reader should not refuse the volume for them.
