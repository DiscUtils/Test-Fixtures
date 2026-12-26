# udf-2k-inv-symlink-008

**Facts** (generated from the build log and the tally): a 8 MiB image; UDF 2.01 (minimum read 2.01, minimum write 2.01, maximum write 2.01) with 2048-byte blocks; partition maps type1; a free space bitmap.

Break of UDF-INV-SYMLINK-008 (A symlink path component of type 2 (root), 3 (parent) or 4 (current) has lengthComponentIdent 0, with no identifier bytes after its 4-byte header): lengthComponentIdent of the pathComponent of path component 0 of the file data of the symlink at path /subject = 4. Paths are those of the base in the record; here they lie under `/cases/UDF-INV-SYMLINK-008`. The volume is the plain one of its medium and revision with this one thing wrong; checksums are right unless they are the subject. Readers differ here, and the manifest's `expect` holds the one right answer. One kind of reader takes the name that a component of kind `..` or `.` announces, and loses its place.
