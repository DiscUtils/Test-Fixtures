# squashfs-topic-files

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 51 inodes, 3 fragment blocks, an export table, 1 attribute list.

One disk for 12 cases, each in the folder /cases/<ID>: files, their tails and links to them.
A reader with the mistake of SQUASHFS-FILE-001 reads a word for the tail of an empty file: bytes of the next inode.
On this image `one-word-more` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
A reader with the mistake of SQUASHFS-FILE-002 does not read the tail: a 0 byte, or an empty file.
On this image `tail-dropped` (silent zeros) of `wrongreaders.py` differs from Linux.
A reader with the mistake of SQUASHFS-FILE-005 does not read the tail: the file is zeros.
On this image `tail-dropped` (silent zeros) of `wrongreaders.py` differs from Linux.
A reader with the mistake of SQUASHFS-FILE-006 reads a word for a tail there is not: bytes of the next inode.
On this image `one-word-more` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
A reader with the mistake of SQUASHFS-FILE-010 knows the basic types only: the file fails.
On this image `extended-refused` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
A reader with the mistake of SQUASHFS-FILE-029 does not read the tail: the file is zeros.
On this image `tail-dropped` (silent zeros) of `wrongreaders.py` differs from Linux.
A reader with the mistake of SQUASHFS-FILE-031 knows the basic types only: the file fails.
On this image `extended-refused` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
A reader with the mistake of SQUASHFS-FILE-034 does not read the tail: the file ends in zeros.
On this image `tail-dropped` (silent zeros) of `wrongreaders.py` differs from Linux.
A reader with the mistake of SQUASHFS-FILE-037 gives a file one link, though two names lead to it.
On this image `nlink-fixed` (other data) of `wrongreaders.py` differs from Linux.
A reader with the mistake of SQUASHFS-FILE-039 does not read the tail: the file is zeros.
On this image `tail-dropped` (silent zeros) of `wrongreaders.py` differs from Linux.
A reader with the mistake of SQUASHFS-DUP-011 reads a word for the tail of an empty file: bytes of the next inode.
On this image `one-word-more` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
SQUASHFS-FRAG-019: Makes of the flag that files share nothing, or everything: reads the wrong copy; no reader is named: the flag says how the writer worked and changes nothing that is stored.
