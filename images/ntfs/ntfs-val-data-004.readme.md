# ntfs-val-data-004

**Facts** (generated from the build log and the tally): an image.

A 16384-byte file whose valid data length says 5000 while its clusters still hold the old content behind it, for a reader that ignores the valid data length and returns those stale bytes instead of zeros. ntfs-3g, The Sleuth Kit and libfsntfs return the zeros, as the server does.
