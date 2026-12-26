# squashfs-diridx-002

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 258 inodes, an export table.

SQUASHFS-DIRIDX-002: Extended directory with i_count 0 despite a long listing (index absent; reader-only form): kernel scans from the start.
A long listing whose folder has no index; no reader is named: one that insists on an index is not plausible, and every other goes through the listing.
