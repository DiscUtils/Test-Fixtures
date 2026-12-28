# Kind: map

Implements corpus-discover step 7, "Map every on-disk anchor key". One produce unit per anchor list with unmapped keys (or per
slice of one). Common rules: corpus-unit.

**Brief supplies:** the todo file of keys (`UNMAPPED <list> <key>` lines, from `unmapped-anchors.py`), the unit slug, the lists the
keys come from.

**Packet / inputs:** `catalog/<fs>/map.tsv` (header `list<TAB>key<TAB>cases<TAB>not_relevant_reason`; its existing rows show how
earlier keys were mapped), the list rows in `.corpus-work/<fs>/lists/on-disk/` (read a row by its `key` column), the catalog
`cases.jsonl` and `invariants.jsonl`. Find cases by search (`id`, `scenario`, field names), never by reading the whole file. Do not
edit `catalog/`.

## Method

Each key gets one row. Many keys share a case:

- a field of plain data maps to its representative case (the case whose form reads or writes that field);
- an enum value the reader does not branch on maps to the representative case of its enum;
- a field of the same layout in another tree (another driver, tool or document) maps to the cases of the primary tree's field at
  the same offset;
- a key with no case: if it names an on-disk form a reader must handle, write a stub to `stubs.jsonl` (`{"id": "K-<unit>-<n>",
  "feature", "area", "scenario", "anchors": ["<the key>"], "pointers": [...], "kind": "case", "mistake": "..."}`, `mistake` as in kind `enumerate`) and map the key to `K-<unit>-<n>` (provisional: the orchestrator numbers the stubs with `number-stubs.py` and replaces the keys in
  `out.tsv` from its `ids.tsv`);
  otherwise `not-relevant` with a reason ("not present at <tag>" row; padding; a field only another format uses; in-memory only).

## Output

`out.tsv`: header as `map.tsv`, one row per key you were given, the `key` exactly as the list's `key` column; `cases`
comma-separated IDs, or `not-relevant` with the reason in the last column. `stubs.jsonl` only when needed. `log.md`: `READ` lines,
`RECORDS <n>` = lines of `stubs.jsonl`.

## Before you finish

Script check: every key of your todo file has exactly one row; every ID named exists in the catalog or in your stubs.

**Gates:** none. **Summary counts:** keys mapped, not relevant, new stubs.
