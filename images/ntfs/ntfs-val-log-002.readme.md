# ntfs-val-log-002

**Facts** (generated from the build log and the tally): an image.

A volume cut off while a background task made and deleted files, with one transaction open in the log (NTFS-VAL-LOG-002). On the stored image churn/f150 is already gone from disk, and the listing Windows gives after its replay holds it again: the deletion never committed. A reader that redoes without undoing does not show that file. This difference is read from the stored image and Windows' listing; no wrong reader has been run against it.
