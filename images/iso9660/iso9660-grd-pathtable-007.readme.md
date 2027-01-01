# iso9660-grd-pathtable-007

**Facts** (generated from the build log and the tally): an image.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. ISO9660-GRD-PATHTABLE-007: put path table record 4 of the path table (little-endian) of the primary descriptor 6 2 le16 0 + put path table record 4 of the path table (big-endian) of the primary descriptor 6 2 be16 0. The mistake it shows: Indexes the path table with parent number 0, outside the table, and crashes. That is the strict answer. A lenient reader opens it, and gives exactly what the manifest says for one.

This does not hold here: The parent directory number of each path table record is the number of an earlier record (the root record holds 1), except where a volume of more than 65535 directories records it truncated to 16 bits (ISO9660-VAL-PATHTABLE-003).
