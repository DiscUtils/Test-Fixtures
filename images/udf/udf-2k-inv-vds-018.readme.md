# udf-2k-inv-vds-018

**Facts** (generated from the build log and the tally): a 8 MiB image; UDF with 2048-byte blocks; no free space map in the partition header.

Break of UDF-INV-VDS-018 (At least one of the main and reserve volume descriptor sequences of an anchor holds a primary volume descriptor, so a reader can load the volume): descTag.tagIdent of the primaryVolDesc (tag identifier 1) at position 0 of the main volume descriptor sequence = le16 0; descTag.tagIdent of the primaryVolDesc (tag identifier 1) at position 0 of the reserve volume descriptor sequence = le16 0. The volume is the plain one of its medium and revision with this one thing wrong; checksums are right unless they are the subject. Readers differ here, and the manifest's `expect` holds the one right answer. One kind of reader mounts without any primary volume descriptor.
