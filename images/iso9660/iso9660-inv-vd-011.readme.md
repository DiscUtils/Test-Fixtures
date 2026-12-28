# iso9660-inv-vd-011

**Facts** (generated from the build log and the tally): an image.

This does not hold here: Each 17-byte date of the primary volume descriptor is sixteen digits in range (year 1 to 9999, month 1 to 12, day 1 to 31, hour 0 to 23, minute and second 0 to 59, hundredths) with an offset byte from -48 to +52, or sixteen digits 0 with offset 0 (writer-made exception: in a time zone east of UTC+13, mkisofs, genisoimage, makefs unless a reproducible timestamp is set, and bsdtar (libarchive) record an offset up to +56).
