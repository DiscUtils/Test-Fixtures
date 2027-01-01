# udf-dmg-vds-076

**Facts** (generated from the build log and the tally): a 8 MiB image; UDF 2.01 (minimum read 2.01, minimum write 2.01, maximum write 2.01) with 2048-byte blocks; partition maps type1; a free space bitmap.

For UDF-DMG-VDS-076: the sixteen blocks of the main volume descriptor sequence are zero, as after a lost stretch of the disk, and the reserve sequence is as mkudffs wrote it. Linux 7.3 logs that the primary volume descriptor is missing, reads the reserve sequence and shows the whole volume; Windows Server 2025 reads it whole too. 7-Zip 23.01 reads the main sequence only and finds no volume.
