# udf-2k-inv-vds-071

**Facts** (generated from the build log and the tally): a 8 MiB image; UDF 2.01 (minimum read 2.01, minimum write 2.01, maximum write 2.01) with 2048-byte blocks; partition maps type1; a free space bitmap.

Break of UDF-INV-VDS-071 (The recordingDateAndTime of a descriptor is a valid timestamp: month 1 to 12, day 1 to 31, hour 0 to 23, minute 0 to 59, second 0 to 59): recordingDateAndTime month of the primaryVolDesc of the descriptor with tag identifier 1 at position 0 of the main volume descriptor sequence = 13; recordingDateAndTime month of the primaryVolDesc of the descriptor with tag identifier 1 at position 0 of the reserve volume descriptor sequence = 13. The volume is the plain one of its medium and revision with this one thing wrong; checksums are right unless they are the subject. Linux takes it. A reader that is too strict refuses the volume for month 13.
