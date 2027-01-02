# ntfs-dmg-record-010

**Facts** (generated from the build log and the tally): an image.

A torn file record: the second stride holds 16 changed content bytes and no longer ends in the update sequence number. The server, ntfs-3g and The Sleuth Kit report an error for the file, while ntfs3 and libfsntfs return the torn content without one.
