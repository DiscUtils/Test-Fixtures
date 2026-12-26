# udf-2k-past-linux-5-0-streams

**Facts** (generated from the build log and the tally): a 8 MiB image; UDF 2.01 (minimum read 2.01, minimum write 2.01, maximum write 2.01) with 2048-byte blocks; partition maps type1; a free space bitmap.

A file and a folder that had a stream directory until Linux 5.0 wrote their entries again: the driver cleared the link to it. The stream directories themselves still lie in their blocks, and nothing names them any more. A right reader shows both objects without streams. One that looks for lost entries, or trusts the link count of an entry that nothing names, shows more than the volume holds.
