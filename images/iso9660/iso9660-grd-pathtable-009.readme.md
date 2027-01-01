# iso9660-grd-pathtable-009

**Facts** (generated from the build log and the tally): an image.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. ISO9660-GRD-PATHTABLE-009: put path table record 2 of the path table (little-endian) of the primary descriptor 0 1 00 + put path table record 2 of the path table (big-endian) of the primary descriptor 0 1 00. The mistake it shows: Loops on a zero-length record or reads past the table. That is the strict answer. A lenient reader opens it, and gives exactly what the manifest says for one.

This does not hold here: Every path table record has a directory identifier length of at least 1 and lies wholly inside the path table size.
