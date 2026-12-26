# squashfs-topic-folders

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 557 inodes, 1 fragment block, an export table, 1 attribute list.

One disk for 9 cases, each in the folder /cases/<ID>: folders.
A reader with the mistake of SQUASHFS-DIR-001 reads a header from an empty folder too: another folder's names.
On this image `header-at-least` (other data) of `wrongreaders.py` differs from Linux.
A reader with the mistake of SQUASHFS-DIR-002 takes the count field 0 for no entries: the folder is empty.
On this image `count-as-is` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
A reader with the mistake of SQUASHFS-DIR-019 knows the basic types only: the objects behind the entries fail.
On this image `extended-refused` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
A reader with the mistake of SQUASHFS-DIR-022 takes the count field for the number of entries: the last name of each folder is missing.
On this image `count-as-is` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
A reader with the mistake of SQUASHFS-DIR-027 gives a file one link, though two names lead to it.
On this image `nlink-fixed` (other data) and `extended-refused` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
A reader with the mistake of SQUASHFS-DIR-036 reads a header from an empty folder too: another folder's names, or an error.
On this image `header-at-least` (other data) of `wrongreaders.py` differs from Linux.
SQUASHFS-DIR-006: Makes the root its own parent: another number for its ..; no reader is named: only the number that readdir gives beside a name changes, which stat does not repeat.
SQUASHFS-DIR-034: Gives all entries the header's inode number; no reader is named: only the number that readdir gives beside a name changes, which stat does not repeat.
SQUASHFS-DIRIDX-012: An extended folder whose index has no entries; no reader is named: one that insists on an index is not plausible, and every other goes through the listing.
