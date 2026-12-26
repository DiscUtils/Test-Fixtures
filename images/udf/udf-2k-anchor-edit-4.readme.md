# udf-2k-anchor-edit-4

**Facts** (generated from the build log and the tally): a 8 MiB image; UDF 2.01 (minimum read 2.01, minimum write 2.01, maximum write 2.01) with 2048-byte blocks; partition maps type1; a free space bitmap.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. UDF-ANCHOR-007: udf:anchor.at_candidate & !udf:anchor.at256 & !udf:anchor.at_last & !udf:anchor.at_last_256. The mistake it shows: looks at the usual three places only: no volume. That is the strict answer. A lenient reader opens it, and gives exactly what the manifest says for one.

The only anchor is one block before the last one, as when a drive reports a disc one block too long. The three usual places are empty, and only a reader that also tries the blocks near the end opens the volume.
