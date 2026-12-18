#!/bin/bash
# Trigger of EXT4-DIR-008: a deleted entry merged into the previous entry and its bytes zeroed (kernel v5.13 and later).
# subject: a directory with three names, the middle one unlinked; control: the same three names, none unlinked.
set -eu
ID=EXT4-DIR-008
D="$MNT/cases/$ID"
mkdir -p "$D/subject" "$D/control"
for d in subject control; do
  for n in keep-first victim-entry-name keep-last; do
    $CONTENT write "$D/$d/$n" --seed "$SEED" --identity "/cases/$ID/$d/$n" --size 50
  done
done
rm "$D/subject/victim-entry-name"
sync -f "$MNT"
