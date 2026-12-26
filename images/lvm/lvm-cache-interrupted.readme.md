# lvm-cache-interrupted

**Facts** (generated from the build log and the tally): a 200 MiB image.

An `lvconvert --uncache` that stopped halfway. The volume already has its own segments, while a visible `_corig` still holds the cache segment and names the volume as its origin: a reader that follows it goes round in a circle.
