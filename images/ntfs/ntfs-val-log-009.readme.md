# ntfs-val-log-009

**Facts** (generated from the build log and the tally): an image.

The machine was switched off after a run of renames whose last log records lie only in the tail page at the front of the log. A replay that looks only at the record pages in their places misses them: on a copy without the tail pages Windows shows the old names.
