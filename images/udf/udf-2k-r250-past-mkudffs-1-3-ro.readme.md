# udf-2k-r250-past-mkudffs-1-3-ro

**Facts** (generated from the build log and the tally): a 8 MiB image; UDF 2.50 (minimum read 2.50, minimum write 2.50, maximum write 2.50) with 2048-byte blocks; partition maps type1; a free space bitmap.

A volume that calls itself 2.50 but has no metadata partition, as mkudffs up to 1.3 made on request. A reader that insists on the partition refuses a volume that is otherwise simple.
