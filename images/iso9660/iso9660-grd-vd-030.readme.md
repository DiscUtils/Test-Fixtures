# iso9660-grd-vd-030

**Facts** (generated from the build log and the tally): an image.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. ISO9660-GRD-VD-030: put root directory record of the primary descriptor 0 1 00. The mistake it shows: Reads the root as an empty record or with a shifted record: empty listing, garbage names or an overread. That is the strict answer. A lenient reader opens it, and gives exactly what the manifest says for one.

This does not hold here: The root directory record in the primary volume descriptor is 34 bytes long, has the Directory flag, has the one-byte identifier 00 and names an extent inside the volume space.
