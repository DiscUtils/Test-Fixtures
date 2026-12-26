# Group the open needs of a blind gap review ({fs})

`{needs}` holds, tab-separated: number, worker, verdict of the matcher, what a reader must handle, nearest records, the matcher's reason.
Many workers named the same thing in other words. Put each number in exactly one group: needs belong together when one new disk (or one changed
disk) would settle them all, because they are about the same structure and the same mistake of a program. Do not join two mistakes only because they are
about the same field, and do not judge whether a need is right or worth a disk: someone else does.

Write `{folder}/groups.jsonl`, one object per line, ordered by structure so that neighbours are alike:
`{"title": "<structure: form or damage, and the mistake>", "needs": [<numbers>]}`
Count at the end that every number of the file occurs once, repair what doesn't, and write an empty `{folder}/DONE`. Reply with the number of groups.
