# FAT fixture plan

Written by `make-designs.py plan` from the tables (`cases_*.py`, `breaks_*.py`), `proof-kinds.tsv` and the store; one row for each image of a case is in
[fixture-plan.tsv](fixture-plan.tsv). Not edited by hand.

## Totals

| | Valid | Broken |
|---|---|---|
| Cases with an image designed | 172 | 43 |
| Built, all their images | 0 | 0 |
| Cases without an image | 0 | 0 |
| Images designed | 111 | 43 |
| Images built | 0 | 0 |

How a case is shown (the best of its images): a reader with one named mistake (`mistakes.txt`) gives, where the right one does not,

| Proof | Valid | Broken | Meaning |
|---|---|---|---|
| other data | 63 | 8 | wrong names, data, sizes, times, label or space |
| does not end | 0 | 1 | it goes round for ever, or stops on a division by zero |
| too strict | 42 | 0 | an error or no volume, where the driver reads |
| label | 12 | 0 | another label: held against the tools of `labels.py`, no word of the driver's |
| volume numbers | 4 | 3 | the same files, with another serial number, state, size or free space |
| nothing there, the old data | 0 | 1 | the files that stood there before the damage, where the driver shows an empty root |
| gate | 0 | 19 | a volume, a folder or a file, where the driver refuses it; names or data are wrong |
| gate, the old data | 0 | 1 | a volume, a folder or a file with everything right in it, where the driver refuses it |
| no sibling | 14 | 0 | a reader with the mistake is named, but it reads no volume with the same structure right, so it may fail everywhere: not proven (`siblings.tsv`) |
| Linux refuses | 2 | 0 | the driver refuses a volume that the format allows: a reader that shows its files is right, so there is no wrong one |
| judged | 12 | 0 | no such mistake can be named: the design says what a wrong reader would show |
| Linux's choice | 24 | 10 | another reader or the specification does otherwise, or a refusal is sound too (column `linux_choice`): not counted as proven above |

## Where one label tool disagrees

The label the plan calls right is what at least two of the three tools show. On these images the third shows another one (`make-designs.py try`,
`label-differs.tsv`): a difference among real readers, so an alternative and no mistake.

| Image | Right | fatlabel | mlabel | blkid |
|---|---|---|---|---|

## Without an image

None.
