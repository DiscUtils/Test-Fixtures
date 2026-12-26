# udf-2k-inv-anchor-003

**Facts** (generated from the build log and the tally): a 8 MiB image.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. UDF-INV-ANCHOR-003: descTag.tagIdent of the anchorVolDescPtr at the sector 256 of the volume = le16: 0; descTag.tagIdent of the anchorVolDescPtr at the sector 3839 of the volume = le16: 0; descTag.tagIdent of the anchorVolDescPtr at the sector 4095 of the volume = le16: 0. The mistake it shows: takes the block at 256 for an anchor although its tag has no kind, and mounts. That is the strict answer. A lenient reader opens it, and gives exactly what the manifest says for one.

Break of UDF-INV-ANCHOR-003 (A volume holds at least one valid anchor volume descriptor pointer, at sector 256, at last block minus 256 or at the last block (or at sector 512 on open media)): descTag.tagIdent of the anchorVolDescPtr at the sector 256 of the volume = le16: 0; descTag.tagIdent of the anchorVolDescPtr at the sector 3839 of the volume = le16: 0; descTag.tagIdent of the anchorVolDescPtr at the sector 4095 of the volume = le16: 0. The volume is the plain one of its medium and revision with this one thing wrong; checksums are right unless they are the subject. A reader that does not check it takes the block at 256 for an anchor although its tag has no kind, and mounts.
