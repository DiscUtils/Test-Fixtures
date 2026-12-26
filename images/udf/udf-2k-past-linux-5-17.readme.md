# udf-2k-past-linux-5-17

**Facts** (generated from the build log and the tally): a 8 MiB image; UDF 2.01 (minimum read 2.01, minimum write 2.01, maximum write 2.01) with 2048-byte blocks; partition maps type1; a free space bitmap.

Allocation lists as the driver left them until Linux 5.17, before its extent handling was corrected: extents that run past the end of the file, and preallocation behind a hole. The older kernel wrote them itself. Discs written in those years still hold such files, and the current driver never makes them.
