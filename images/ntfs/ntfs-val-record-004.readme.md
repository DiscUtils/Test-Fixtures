# ntfs-val-record-004

**Facts** (generated from the build log and the tally): an image.

For readers that look past the in-use flag (NTFS-VAL-RECORD-004): freed file records keep their names and data. The folder of 500 names also has free index blocks, but those Windows emptied hold no entry before their end entry, only old names in the slack behind it (NTFS-VAL-INDEX-004 is in ntfs-val-index-004). Nothing was created after the deletions.
