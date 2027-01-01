# iso9660-grd-pathtable-010

**Facts** (generated from the build log and the tally): an image.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. ISO9660-GRD-PATHTABLE-010: put primary descriptor 140 4 le32 1048576. The mistake it shows: Reads past the image as a path table: garbage directories or an overread. That is the strict answer. A lenient reader opens it, and gives exactly what the manifest says for one.

This does not hold here: The type L and type M path table locations of a volume descriptor are not 0, and each table, from its location for the path table size, lies inside the volume space after the volume descriptors.
