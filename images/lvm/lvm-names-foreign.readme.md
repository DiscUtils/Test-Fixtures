# lvm-names-foreign

**Facts** (generated from the build log and the tally): a 100 MiB image.

Two groups share a name and one of them has the system id of another host. lvm2 leaves that one out; a reader that goes by the name alone shows the wrong volumes.
