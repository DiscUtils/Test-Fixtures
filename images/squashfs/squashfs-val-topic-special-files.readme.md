# squashfs-val-topic-special-files

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 24 inodes, 1 fragment block, an export table, 1 attribute list.

One disk for 5 cases, each in the folder /cases/<ID>: devices, fifos and sockets. The other folders under /cases belong to cases taken out on 2026-12-27 (reduced.tsv).
A reader with the mistake of SQUASHFS-VAL-DIR-007 knows folders, files and links in a listing: it breaks off at the first device.
On this image `file-and-folder-types` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
A reader with the mistake of SQUASHFS-VAL-SPECIAL-005 knows the basic types only: the device fails, or loses its attribute.
On this image `extended-refused` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
A reader with the mistake of SQUASHFS-VAL-SPECIAL-006 gives a fifo one link, whatever is stored.
On this image `special-refused` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
A reader with the mistake of SQUASHFS-VAL-SPECIAL-007 knows the basic types only: the fifo fails, or loses its attribute.
On this image `extended-refused` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
A reader with the mistake of SQUASHFS-VAL-SPECIAL-008 knows the basic types only: the socket fails, or loses its attribute.
On this image `extended-refused` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
