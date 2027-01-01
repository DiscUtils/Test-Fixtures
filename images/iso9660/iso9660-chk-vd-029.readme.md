# iso9660-chk-vd-029

**Facts** (generated from the build log and the tally): an image.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. ISO9660-CHK-VD-029: put primary descriptor 6 1 02. The mistake it shows: Interprets an unknown descriptor version silently and lists without any error, or finds no descriptor and lists nothing. That is the strict answer. A lenient reader opens it, and gives exactly what the manifest says for one.

This does not hold here: The volume descriptor version is 1 in a primary, boot record, partition or supplementary descriptor (2 in an enhanced one), and the file structure version of a primary or supplementary descriptor is 1.
