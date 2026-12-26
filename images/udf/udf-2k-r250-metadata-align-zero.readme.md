# udf-2k-r250-metadata-align-zero

**Facts** (generated from the build log and the tally): a 4 MiB image; UDF 2.50 (minimum read 2.50, minimum write 2.50, maximum write 2.50) with 2048-byte blocks; partition maps type1, metadata (the file set on the metadata one); a free space bitmap.

The alignment unit in the map of the metadata partition is 0, and all else in the map is usual. Only a writer that extends the metadata file uses the value, so the volume reads. A reader that rounds or divides by it fails on the 0. `udf-2k-r250-metadata-meta-unobserved` has the 0 beside an allocation unit that breaks the standard's rule, so that one may be refused.
