# udf-2k-anchor-edit-3

**Facts** (generated from the build log and the tally): a 8 MiB image; UDF 2.01 (minimum read 2.01, minimum write 2.01, maximum write 2.01) with 2048-byte blocks; partition maps type1; a free space bitmap.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. UDF-ANCHOR-006: udf:anchor.at512 & udf:anchor.count=1 & udf:anchor.used=512. The mistake it shows: opens the volume but gives a wrong or incomplete listing: not the label and the empty root that the anchor at 512 leads to. That is the strict answer. A lenient reader opens it, and gives exactly what the manifest says for one.

The only anchor is at sector 512, the place the standard keeps for discs that were not closed. A reader that tries the three usual places and stops cannot open this volume.
