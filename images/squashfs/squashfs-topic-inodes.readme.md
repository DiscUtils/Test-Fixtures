# squashfs-topic-inodes

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 43 inodes, 1 fragment block, an export table, 3 attribute lists.

One disk for 11 cases, each in the folder /cases/<ID>: times, modes, owners, links and attributes. The other folders under /cases belong to cases taken out on 2026-12-27 (reduced.tsv).
A reader with the mistake of SQUASHFS-TIME-001 takes time 0 for none given.
On this image `zero-time-unset` (silent zeros) of `wrongreaders.py` differs from Linux.
A reader with the mistake of SQUASHFS-TIME-002 gives each object the volume's time.
On this image `time-of-volume` (other data) of `wrongreaders.py` differs from Linux.
A reader with the mistake of SQUASHFS-TIME-005 takes the time for a signed number: 1969 for 2106.
On this image `signed-time` (other data) of `wrongreaders.py` differs from Linux.
A reader with the mistake of SQUASHFS-INODE-001 reads the size where the driver knows one link: a wrong end.
On this image `tail-dropped` (silent zeros) of `wrongreaders.py` differs from Linux.
A reader with the mistake of SQUASHFS-INODE-002 knows the basic types only: the file fails.
On this image `extended-refused` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
A reader with the mistake of SQUASHFS-INODE-003 gives a file one link, though more names lead to it.
On this image `nlink-fixed` (other data) of `wrongreaders.py` differs from Linux.
A reader with the mistake of SQUASHFS-INODE-028 takes mode 0 for none given: rwxr-xr-x.
On this image `mode-zero-default` (other data) of `wrongreaders.py` differs from Linux.
A reader with the mistake of SQUASHFS-INODE-029 keeps nine bits of the mode: setuid, setgid and sticky are gone.
On this image `mode-nine-bits` (other data) of `wrongreaders.py` differs from Linux.
A reader with the mistake of SQUASHFS-INODE-030 keeps nine bits of the mode: setuid, setgid or sticky is gone.
On this image `mode-nine-bits` (other data) of `wrongreaders.py` differs from Linux.
A reader with the mistake of SQUASHFS-XATTR-011 leaves out an attribute without a value.
On this image `xattr-empty-dropped` (silent zeros) of `wrongreaders.py` differs from Linux.
A reader with the mistake of SQUASHFS-XATTR-079 takes every attribute for a user one: one name for three.
On this image `xattr-all-user` (silent zeros) of `wrongreaders.py` differs from Linux.
