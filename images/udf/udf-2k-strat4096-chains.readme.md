# udf-2k-strat4096-chains

**Facts** (generated from the build log and the tally): a 8 MiB image; UDF 2.01 (minimum read 2.01, minimum write 2.01, maximum write 2.01) with 2048-byte blocks; partition maps type1; a free space bitmap.

Two files with ICB strategy 4096, the way write-once media record a new version of a file: `subject` has one indirect entry and `subject-2` two, and each chain ends with a terminal entry. Every version has a size and data of its own, so the listing shows where a reader stopped. `udf-2k-strat4096-objects-edit` has chains too, with faults in them that a strict reader may refuse.
