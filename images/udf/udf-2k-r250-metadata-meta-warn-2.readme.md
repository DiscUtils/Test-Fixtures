# udf-2k-r250-metadata-meta-warn-2

**Facts** (generated from the build log and the tally): a 4 MiB image; UDF 2.50 (minimum read 2.50, minimum write 2.50, maximum write 2.50) with 2048-byte blocks; partition maps type1, metadata (the file set on the metadata one); a free space bitmap.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. UDF-META-022: udf:meta.file_unrecorded. The mistake it shows: reads the unrecorded extent of the main file: zeros where the root and /file are; both come from the mirror only. That is the strict answer. A lenient reader opens it, and gives exactly what the manifest says for one.

The metadata file's only extent is marked as not recorded, so its blocks must come from the mirror. The root and the one file are there only: where the main file's extent points, the blocks are empty.
