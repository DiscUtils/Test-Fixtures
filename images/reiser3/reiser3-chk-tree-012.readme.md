# reiser3-chk-tree-012

**Facts** (generated from the build log and the tally): a 12 MiB image.

The item head of one file body has a 3.6 key of type 5, which does not exist. A reader that guesses or skips an item of unknown type instead of failing the leaf goes on in silence; its user sees a short file or garbage without an error.
