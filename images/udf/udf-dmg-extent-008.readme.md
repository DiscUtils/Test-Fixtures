# udf-dmg-extent-008

**Facts** (generated from the build log and the tally): a 8 MiB image; UDF 2.01 (minimum read 2.01, minimum write 2.01, maximum write 2.01) with 2048-byte blocks; partition maps type1; a free space bitmap.

A file whose allocation extent descriptor has no descriptors (empty continuation), so the descriptor list ends early and the file's last bytes are missing. It is the own image of UDF-DMG-EXTENT-008, which a shared image also holds among other breaks.
