# lvm-val-thin-unsent

**Facts** (generated from the build log and the tally): a 128 MiB image.

A thin pool whose group text is one transaction ahead of its kernel metadata: the text has the new volume thin-069.new and its create message, which was never sent. The pool and the old volume read; the new volume has no device in the pool and cannot start. A reader that takes a volume without a device as an empty one shows 4 MiB of zeros where this image's view has no content.
