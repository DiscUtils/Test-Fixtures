# fat-12-label-dots-byte-12

**Facts** (generated from the build log and the tally): a 1440 KiB image.

Byte 12 not 0 on the label entry and on a folder's . and .. entries. What a careless reader does with it: shows a short name in lower case when byte 12 is not 0, whatever bit it is; reads the label as a short name and lowers it by the case bits of byte 12.
