# FAT fixture plan

Written by `make-designs.py plan` from the tables (`cases_*.py`, `breaks_*.py`), `proof-kinds.tsv` and the store; one row for each image of a case or break is in
[fixture-plan.tsv](fixture-plan.tsv). Not edited by hand.

## Totals

| | Cases | Breaks |
|---|---|---|
| In the catalog | 440 | 105 |
| With an image designed | 439 | 100 |
| Built, all their images | 439 | 100 |
| Without an image | 1 | 5 |
| Images designed | 310 | 100 |
| Images built | 310 | 100 |

How a case or break is shown (the best of its images): a reader with one named mistake (`mistakes.txt`) gives, where the right one does not,

| Proof | Cases | Breaks | Meaning |
|---|---|---|---|
| other data | 140 | 19 | wrong names, data, sizes, times, label or space |
| other data, the old data | 0 | 4 | what stood there before the break: the driver's way differs from it, and no harm is done |
| does not end | 0 | 3 | it goes round for ever, or stops on a division by zero |
| too strict | 93 | 0 | an error or no volume, where the driver reads |
| label | 26 | 3 | another label: held against the tools of `labels.py`, no word of the driver's |
| volume numbers | 29 | 8 | the same files, with another serial number, state, size or free space |
| nothing there | 2 | 0 | files, where the driver shows an empty root |
| nothing there, the old data | 0 | 3 | the files that stood there before the break, where the driver shows an empty root |
| gate | 0 | 41 | a volume, a folder or a file, where the driver refuses it; names or data are wrong |
| gate, the old data | 0 | 1 | a volume, a folder or a file with everything right in it, where the driver refuses it |
| no sibling | 41 | 0 | a reader with the mistake is named, but it reads no volume with the same structure right, so it may fail everywhere: not proven (`siblings.tsv`) |
| Linux refuses | 8 | 0 | the driver refuses a volume that the format allows: a reader that shows its files is right, so there is no wrong one |
| judged | 53 | 0 | no such mistake can be named: the design says what a wrong reader would show |
| Linux's choice | 47 | 18 | another reader or the specification does otherwise, or a refusal is sound too (column `linux_choice`): not counted as proven above |

## Where one label tool disagrees

The label the plan calls right is what at least two of the three tools show. On these images the third shows another one (`make-designs.py try`,
`label-differs.tsv`): a difference among real readers, so an alternative and no mistake.

| Image | Right | fatlabel | mlabel | blkid |
|---|---|---|---|---|
| fat-16-entry-volume-bits | DATA    TXT | DATA    TXT | DATA    TXT | none |
| fat-12-label-attribute-28-used | TESTLABEL | TESTLABEL | TESTLABEL | none |
| fat-32-label-attribute-28-used | TESTLABEL | TESTLABEL | TESTLABEL | none |
| fat-12-label-with-slot-before | MY~DISK | MY~DISK | MY.DISK | MY~DISK |
| fat-32-label-with-slot-before | MY~DISK | MY~DISK | MY.DISK | MY~DISK |
| fat-inv-attr-001-b0 | none | SUBDIR | none | none |
| fat-inv-attr-002-b0 | HELLO   TXT | HELLO   TXT | HELLO   TXT | none |
| fat-inv-lfn-008-b0 | Bt | Bt | Bt | none |

## Without an image

| Id | Why |
|---|---|
| FAT-BOOT-024 | the case is the sector size of the device below, 4096 bytes: the image is the plain FAT16 volume, and the view's device has 512 |
| FAT-INV-BPB-007-b1 | a disk shorter than one sector: the VM and the VHDX container round a disk up to whole sectors, so the driver would see zeros behind the 256 bytes and not a failed read |
| FAT-INV-BPB-008-b0 | retired: the driver refuses it, and everything behind the refusal is right, so a reader that doesn't look shows nothing wrong |
| FAT-INV-DIR-002-b0 | retired: the driver refuses it, and everything behind the refusal is right, so a reader that doesn't look shows nothing wrong |
| FAT-INV-DIR-007-b2 | bits 28 to 31 of a folder's first cluster are set: a reader that drops them opens the folder that the entry means, one that keeps them finds nothing; none shows a wrong result |
| FAT-INV-SFN-002-b3 | retired: a zero byte in the extension shows the mistake that one in the first part shows (break 2) |
