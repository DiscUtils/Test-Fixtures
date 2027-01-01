# ntfs-val-log-004

**Facts** (generated from the build log and the tally): an image.

A volume cut off with changes only in a log of version 2.0, for a reader that replays such a log (NTFS-VAL-LOG-004). Renames, a deletion, a size change and a new folder followed an idle half minute, so their home records lag behind the log. Windows Server 2025 replays it in a writable child and the view is its listing afterwards. Our own readers do not replay; the outside readers were given the volume after the mount, so nothing here shows that they replay.
