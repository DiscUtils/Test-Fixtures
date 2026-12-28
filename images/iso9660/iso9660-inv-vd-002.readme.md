# iso9660-inv-vd-002

**Facts** (generated from the build log and the tally): an image.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. ISO9660-INV-VD-002: put primary descriptor 0 1 00 + put primary descriptor 156 32 copy: the 32 bytes of the directory record of path /SUB in the plain tree + put primary descriptor 156 1 22 + put primary descriptor 188 2 0100. The mistake it shows: Dereferences a missing descriptor or returns an empty root instead of an error. ecma-119 7.7.2 a (the sequence shall contain one primary descriptor). Element 0: no descriptor describes a tree, so both readers refuse; a reader that takes sector 16 as the primary whatever its type lists A.TXT alone. Element 1: a lenient reader takes the Joliet tree with that descriptor's own fields and lists the base's Joliet listing. Linux: refuses element 0; differs on element 1 only in giving no warning, mounting the Joliet tree alone (not-detected); with nojoliet it refuses.

This does not hold here: The volume descriptor sequence holds a primary volume descriptor (type 1).
