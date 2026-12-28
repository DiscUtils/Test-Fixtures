# iso9660-inv-jname-005

**Facts** (generated from the build log and the tally): an image.

This does not hold here: Every surrogate code unit in a Joliet identifier belongs to a pair: a high surrogate (D800 to DBFF) immediately followed by a low one (DC00 to DFFF), except a high surrogate that bsdtar leaves alone (ISO9660-JNAME-010): as the last code unit of a name it cuts at 64 units (103 with joliet=long), or directly before the 3-digit number it gives a duplicate name, where the number overwrites the low one (before the dot, if the name has one).
