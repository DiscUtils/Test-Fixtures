# squashfs-topic-links-names

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 61 inodes, 1 fragment block, an export table, 1 attribute list.

One disk for 15 cases, each in the folder /cases/<ID>: link targets and names in folders.
A reader with the mistake of SQUASHFS-SYMLINK-001 leaves out the target's last byte.
On this image `link-ends-with-nul` (other data) of `wrongreaders.py` differs from Linux.
A reader with the mistake of SQUASHFS-SYMLINK-002 leaves out the target's last byte.
On this image `link-ends-with-nul` (other data) of `wrongreaders.py` differs from Linux.
A reader with the mistake of SQUASHFS-SYMLINK-003 leaves out the target's last byte: an empty target.
On this image `link-ends-with-nul` (silent zeros) of `wrongreaders.py` differs from Linux.
A reader with the mistake of SQUASHFS-SYMLINK-005 takes 1024 bytes for the most: the link fails.
On this image `link-1024` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
A reader with the mistake of SQUASHFS-SYMLINK-007 leaves out the target's last byte.
On this image `link-ends-with-nul` (other data) of `wrongreaders.py` differs from Linux.
A reader with the mistake of SQUASHFS-SYMLINK-008 leaves out the target's last byte: no valid UTF-8.
On this image `link-ends-with-nul` (other data) of `wrongreaders.py` differs from Linux.
A reader with the mistake of SQUASHFS-SYMLINK-010 gives an extended link no attributes: the word behind the target is not read.
On this image `no-xattrs-behind-target` (silent zeros) of `wrongreaders.py` differs from Linux.
A reader with the mistake of SQUASHFS-NAME-003 takes the size for a signed byte: the listing breaks off at the name.
On this image `name-127` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
A reader with the mistake of SQUASHFS-NAME-005 orders names by signed bytes: a lookup ends before it gets to them.
On this image `signed-bytes` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
A reader with the mistake of SQUASHFS-NAME-009 orders names by signed bytes: a lookup ends before it gets to them.
On this image `signed-bytes` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
A reader with the mistake of SQUASHFS-NAME-013 takes upper and lower case for alike: one file for two names.
On this image `case-blind` (other data) of `wrongreaders.py` differs from Linux.
A reader with the mistake of SQUASHFS-NAME-017 takes the backslash for a separator: gives the data of the file in the folder.
On this image `backslash-splits` (other data) of `wrongreaders.py` differs from Linux.
A reader with the mistake of SQUASHFS-NAME-018 leaves out every name that begins with a dot.
On this image `dot-names-left-out` (other data) of `wrongreaders.py` differs from Linux.
A reader with the mistake of SQUASHFS-NAME-019 trims names: the line feed is lost, and the file does not open.
On this image `names-trimmed` (other data) of `wrongreaders.py` differs from Linux.
A reader with the mistake of SQUASHFS-SYMLINK-019 decodes the target as UTF-8: other bytes.
On this image `target-as-utf-8` (other data) of `wrongreaders.py` differs from Linux.
