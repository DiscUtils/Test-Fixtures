# reiser3-chk-xattr-010

**Facts** (generated from the build log and the tally): a 12 MiB image.

The header of one attribute value holds a sum that does not match the value. A reader that does not compare the sum returns a damaged value as sound; its user sees a wrong value where the driver gives an error for that attribute.
