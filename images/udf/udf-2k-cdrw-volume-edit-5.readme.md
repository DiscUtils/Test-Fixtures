# udf-2k-cdrw-volume-edit-5

**Facts** (generated from the build log and the tally): a 8 MiB image; UDF 2.01 (minimum read 2.01, minimum write 2.01, maximum write 2.01) with 2048-byte blocks; partition maps sparable; a free space bitmap.

Files were moved to spare packets one after another, and the table lists them in that order, not sorted, with an entry marked as unused space among them. The Linux driver stops at the mark and shows the old text of the files listed behind it; a reader that looks at the whole list shows the current text. That is the right answer: the mark speaks of its own entry only, and the table's length says how many entries there are.
