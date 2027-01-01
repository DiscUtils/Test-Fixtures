# udf-val-ea-031

**Facts** (generated from the build log and the tally): a 8 MiB image; UDF 1.50 (minimum read 1.50, minimum write 1.50, maximum write 1.50) with 2048-byte blocks; partition maps type1, virtual (the file set on the virtual one); no free space map in the partition header.

UDF-VAL-EA-031 (verificationID of the LVExtensionEA of the VAT file entry (attribute at EA offset 24, implementation use at attribute byte 48) = le64 (uniqueID of the VAT file entry + 1).): verificationID of the LVExtensionEA of the VAT file entry (attribute at EA offset 24, implementation use at attribute byte 48) = le64 (uniqueID of the VAT file entry + 1). The volume is the plain one of its medium and revision with this one thing wrong; checksums are right unless they are the subject. A reader that does not check it shows the name and the counts of the volume from an attribute that belongs to another table. Linux does not show this, so only the standard speaks for the right answer.
