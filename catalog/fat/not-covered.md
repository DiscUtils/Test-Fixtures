# FAT: cases and breaks no fixture holds

Every live case and break without an image of its own, with the reason; a retired break is marked. A person reviews this list (corpus-build, "Done means").

## Cases

- FAT-BOOT-024: the case is the sector size of the device below, 4096 bytes. The image is the plain FAT16 volume, and the view's device has 512.
- FAT-FSINFO-016, in part: a volume that is right in all else and whose FSInfo sector 0xFFFF is behind the end of the disk cannot be made. FAT32 needs 65525 clusters, so with the
  reserved sectors and the FAT it is always longer than 65535 sectors. `fat-32-info-ffff-off-disk` has 32232 clusters, which a strict reader refuses as in FAT-BPB-021; only the
  lenient answer shows what a reader makes of the FSInfo number.
- FAT-BPB-052 and FAT-INV-DIR-002 (b2): the names are listed by a reader that reads on, but nothing on the disk gives the contents, so there is no lenient answer.

## Breaks

- FAT-INV-BPB-007-b1 (retired 2026-12-23): a disk shorter than one sector. The VM and the VHDX container round a disk up to whole sectors, so the driver would see zeros
  behind the 256 bytes and no failed read.
- FAT-INV-BPB-008-b0 (retired 2026-12-23): the media byte is 0xF7. The driver refuses the volume; a reader that doesn't look at the byte shows everything right.
- FAT-INV-DIR-002-b0 (retired 2026-12-23): a folder without its dot entries. The driver refuses the folder; a reader that doesn't look for them lists every file right.
- FAT-INV-DIR-007-b2 (retired 2026-12-23): bits 28 to 31 of a folder's first cluster are set. A reader that drops them opens the right folder, one that keeps them finds
  nothing; none shows a wrong result.
- FAT-INV-SFN-002-b3 (retired 2026-12-24): a zero byte in the extension of a short name. A reader that skips it fails on the zero byte in the first part (b2) as well.

## Second values without an image

Twelve images were taken out on 2026-12-24: another image of the same case shows the same mistake, or no mistake could be named for the value. The case is held; these values of it are on no image:

- FAT-BPB-017: 65535 sectors per track and heads (0 is held). No mistake could be named for it; a reader that refuses large values has no image here.
- FAT-BPB-040: media byte 0xF7 (0xF1). FAT-BPB-041: sectors of 256 bytes (128).
  FAT-BPB-054: sectors of 16384 and 32768 bytes (8192).
- FAT-ROOT-015: 511 root entries (17). FAT-ROOT-017: sectors of 2048 and 4096 bytes (1024). FAT-STATE-015: signature 0xFF (0x00), on FAT16 and FAT32.
- FAT-FSINFO-009: a volume of 8 reserved sectors (32). FAT-LABEL-015 had an image of its own; `fat-12-label-times` holds it.

## Held, but not from the writer that the record names

The bytes are the record's; a field edit or another of its routes makes them. What such a writer does besides is not in the images.

- The FreeDOS routes of FAT-CHAIN-032, FAT-LFN-036 (kernel), FAT-LABEL-028, FAT-LABEL-030 and FAT-ROOT-016 (format) are not taken.
- dosfstools 3.0.15 for FAT-LABEL-004 and FAT-LABEL-009, and mkfs.fat 4.1 for FAT-BPB-057 and FAT-CHAIN-003: edits. FAT-BPB-045 and FAT-BOOT-030 are made with
  3.0.17, FAT-BPB-053 with 4.2. FAT-TABLE-028 is an edit too, for 3.0.17's `-l`.
- The power cut of FAT-CHAIN-034 is an edit.

## Held, but no wrong reader proves it

The kinds `no sibling`, `Linux refuses`, `judged` and `Linux's choice` in [fixture-plan.md](fixture-plan.md): the image has the form, and nothing shows that a
reader with the named mistake fails on it and on nothing else.

What the volumes that Linux refuses hold is in [refused-trees.tsv](refused-trees.tsv).
