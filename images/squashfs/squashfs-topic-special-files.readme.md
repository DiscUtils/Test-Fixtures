# squashfs-topic-special-files

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 24 inodes, 1 fragment block, an export table, 1 attribute list.

One disk for 8 cases, each in the folder /cases/<ID>: devices, fifos and sockets.
A reader with the mistake of SQUASHFS-DEV-010 knows the basic types only: the device fails, or loses its attribute.
On this image `extended-refused` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
A reader with the mistake of SQUASHFS-DIR-018 knows folders, files and links in a listing: it breaks off at the first device.
On this image `file-and-folder-types` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
A reader with the mistake of SQUASHFS-IPC-001 knows files, folders and links only: the fifo fails.
On this image `special-refused` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
A reader with the mistake of SQUASHFS-IPC-003 gives a fifo one link, whatever is stored.
On this image `special-refused` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
SQUASHFS-IPC-006: Takes the kind of node from the mode, which holds permissions only: the node fails; no reader is named: every volume has it, so a reader that is wrong here reads none.
A reader with the mistake of SQUASHFS-IPC-002 knows files, folders and links only: the socket fails.
On this image `special-refused` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
A reader with the mistake of SQUASHFS-IPC-004 knows the basic types only: the fifo fails, or loses its attribute.
On this image `extended-refused` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
A reader with the mistake of SQUASHFS-IPC-005 knows the basic types only: the socket fails, or loses its attribute.
On this image `extended-refused` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
