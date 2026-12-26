# Breaks cut by the reader test (SI-111)

The breaks that `catalog/udf/pruned.tsv` lists as `ID/n`, and the break files of the rules it lists as `ID`, taken out of the catalog
on the user's decision. All numbers here are the old element numbers.

- `breaks.jsonl`: the cut break elements of rules that stayed, with their `expected` entries (a retired rule keeps its own in the catalog)
- `breaks/`: the break files; `breaks-results.tsv`: what Linux 7.3 and udfinfo 2.3 did with them
- `elements.tsv`: old and new element number of the breaks that moved up in their rule
