# exfat-val-label-007

**Facts** (generated from the build log and the tally): a 16 MiB image.

A root without a label entry. What a careless reader does with it: requires the entry and fails to open, or takes the label from another root entry, instead of reporting no label. Specification 7.3 allows 0 entries. Linux treats a missing entry as an empty label (dir.c:1299) and fsck.exfat gives no message. No current writer leaves this: mkfs.exfat and FatFs always write 83h, and mkexfatfs without -n leaves a 03h slot (EXFAT-VAL-LABEL-008). relan reports an empty label.
