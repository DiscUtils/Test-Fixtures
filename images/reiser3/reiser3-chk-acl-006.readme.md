# reiser3-chk-acl-006

**Facts** (generated from the build log and the tally): a 12 MiB image.

The access ACL of a file holds an entry of 8 bytes with the unknown tag 0x40, with a right attribute sum. A reader that guesses the length of an ACL entry with an unknown tag loses its place; its user sees invented rights from there on.
