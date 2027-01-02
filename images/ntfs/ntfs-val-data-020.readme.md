# ntfs-val-data-020

**Facts** (generated from the build log and the tally): an image.

A program had reserved room behind the end of its file when the power went. Windows gives such clusters back at the last close, so the machine was switched off with the file open; the volume was then mounted once and closed, so no log needs a replay. The spare clusters hold lines of a deleted file, which shows a reader that returns them.
