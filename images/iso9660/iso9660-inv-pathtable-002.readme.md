# iso9660-inv-pathtable-002

**Facts** (generated from the build log and the tally): an image.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. ISO9660-INV-PATHTABLE-002: put path table record identifier of path table record 4 of the path table (little-endian) of the primary descriptor 2 1 58 + put path table record identifier of path table record 4 of the path table (big-endian) of the primary descriptor 2 1 58. The mistake it shows: A reader that uses the table shows a missing or extra directory or lists another extent's content. ecma-119 7.9.4 and 10.4. A lenient reader lists through the directory records, or reads the table with its recorded values. Linux differs: not-detected, it reads no path table and lists through the directory records (names with A to Z lowered). That is the strict answer. A lenient reader opens it, and gives exactly what the manifest says for one.

This does not hold here: A path table holds exactly one record for each directory of its hierarchy, with that directory's identifier, extent location and parent.
