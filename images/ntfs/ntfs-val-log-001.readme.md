# ntfs-val-log-001

**Facts** (generated from the build log and the tally): an image.

The volume was cut off after a flush, so the image holds old names, sizes and folders and only the log holds the later renames, deletes and the resize. A reader that does not replay the log shows the old state. The view is the listing Windows gave after it replayed the log on a writable copy.
