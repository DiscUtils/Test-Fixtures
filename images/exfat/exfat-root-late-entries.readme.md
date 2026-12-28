# exfat-root-late-entries

**Facts** (generated from the build log and the tally): a 16 MiB image.

The label, up-case and bitmap entries lie in the second cluster of the root. What a careless reader does with it: searches only the first cluster of the root for system entries, so it reports no label or GUID, or cannot find the up-case table. The default route is a field edit because no writer moves the label, bitmap or up-case entry behind a full cluster; the writer route (GUID only) shows the form for readers that read the GUID. FatFs searches the bitmap entry in the first root cluster only (fatfs:source/ff.c:3560) and would refuse the field-edit image; exfat-spec section 3.1.10 describes the root by its FAT chain, so the right reader finds them.
