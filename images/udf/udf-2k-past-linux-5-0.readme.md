# udf-2k-past-linux-5-0

**Facts** (generated from the build log and the tally): a 8 MiB image; UDF 2.01 (minimum read 2.01, minimum write 2.01, maximum write 2.01) with 2048-byte blocks; partition maps type1; a free space bitmap.

What the driver lost or left out until Linux 5.0 when it wrote an entry again: the permissions to delete and to change attributes. The older kernel wrote it. No object here had a stream directory to lose; `udf-2k-past-linux-5-0-streams` has two that did.
