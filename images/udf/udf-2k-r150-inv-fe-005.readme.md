# udf-2k-r150-inv-fe-005

**Facts** (generated from the build log and the tally): a 8 MiB image; UDF 1.50 (minimum read 1.50, minimum write 1.50, maximum write 2.01) with 2048-byte blocks; partition maps type1; a free space bitmap.

Break of UDF-INV-FE-005 (The fileLinkCount of a file or directory entry that a directory names is at least 1; 0 is accepted only on an entry read as a hidden system inode (VAT, metadata, metadata mirror, metadata bitmap)): fileLinkCount of the fileEntry of path /f1 (FE, tag 261) = le16 0. Paths are those of the base in the record; here they lie under `/cases/UDF-INV-FE-005`. The volume is the plain one of its medium and revision with this one thing wrong; checksums are right unless they are the subject. Readers differ here, and the manifest's `expect` holds the one right answer. One kind of reader opens a file that no entry should name, as its link count is 0.
