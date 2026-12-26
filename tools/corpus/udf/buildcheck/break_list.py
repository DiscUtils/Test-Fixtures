"""Writes break-list.tsv: one row per live break; which to build first, and which others are a really different failure.

role: only (the rule has one break), first, different (build it too), same (the same failure again: build it only when it is free).
Run from the repository root: python tools/corpus/udf/buildcheck/break_list.py. Stops when a rule with several breaks has no line in CHOICE.
"""
import json, os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
CHOICE = {   # rule: {element: (role, why)}; the element left out is the first choice
 'EA-013': {1: ('same', 'again a device node without its device specification attribute')},
 'EA-018': {1: ('different', 'the start lies inside the area but in the middle of an attribute; the first lies past its end')},
 'FE-007': {1: ('different', 'the attribute area runs out of the block, so the descriptors start outside it'),
            2: ('different', 'each length fits the block and only their sum passes it, through the attribute length')},
 'FE-012': {1: ('different', 'the size is below what the descriptors map; the first is above it')},
 'FID-005': {1: ('different', 'the cut is inside the fixed part; the first cuts the name')},
 'FSD-006': {1: ('different', 'the block is inside the medium and past a partition of length 0; the first is past the medium')},
 'FTYPE-015': {1: ('different', 'the first block is a hole (Linux 7.3 oopses); the first choice has no extent')},
 'LVID-005': {1: ('different', 'the partition count overflows; the first overflows the implementation use length')},
 'LVID-008': {1: ('different', 'too few partitions; the first has too many')},
 'META-010': {1: ('different', 'a type the reader accepts, so it goes unnoticed; the first is refused and the mirror is used')},
 'META-014': {1: ('different', 'the descriptors run out of the block; the first has none')},
 'META-031': {1: ('different', 'the location names another file; the first names a damaged entry')},
 'PMAP-026': {1: ('different', 'the end overlaps and the start is right; the first moves the start')},
 'PMAP-041': {1: ('different', 'the bitmap lies outside the partition; the first is too short')},
 'PMAP-042': {1: ('same', 'the tag check fails on the checksum: the general rule for tag checksums holds it'),
              2: ('same', 'the tag check fails on the location: the general rule for tag locations holds it')},
 'SPACE-003': {0: ('same', 'the free count is filled in, so nothing reads the short bitmap; the first choice makes readers count it')},
 'SPACE-046': {1: ('same', 'the other half of the same address')},
 'SPARING-002': {1: ('different', 'packet length 0 is a division by zero; the first is only no power of two')},
 'SPARING-006': {1: ('same', 'the tag check fails on the location instead of the identifier')},
 'SPARING-014': {0: ('different', 'inside the medium but on live blocks; the first choice is outside the medium')},
 'STREAM-020': {1: ('same', 'the tag check fails on the CRC instead of the identifier'),
                2: ('different', 'the entry runs past the directory\'s end')},
 'STREAM-025': {1: ('different', 'the parent bit hides the stream; the first makes it a directory')},
 'SYMLINK-001': {1: ('different', 'the component header itself is cut; the first cuts the identifier')},
 'SYMLINK-013': {1: ('different', 'half a 16-bit character; the first has an unknown compression ID')},
 'VAT-004': {1: ('different', 'the entry is valid and lies too far from the end; the first has no valid entry')},
 'VAT-013': {1: ('different', 'an old table under a new map; the first is a new table under an old map')},
 'VAT-014': {0: ('different', 'a type the reader accepts; the first choice is refused')},
 'VAT-025': {1: ('different', 'the link points forward; the first points at itself (a loop)')},
 'VAT-029': {1: ('different', 'the newest table has the other form; in the first an older table is the newest')},
 'VDS-011': {1: ('different', 'the other of the two descriptors is missing')},
 'VDS-017': {1: ('different', 'the length byte is wrong; the first has the compression ID wrong'),
             2: ('same', 'the compression ID again, in another field')},
 'VDS-051': {1: ('different', 'the length does not fit the type; the first has an unknown type')},
 'VDS-054': {1: ('different', 'the extent names another descriptor; the first is empty')},
}


def main():
    rows, bad, used = [], [], set()
    with open('catalog/udf/invariants.jsonl', encoding='utf-8') as f:
        rules = [r for r in map(json.loads, f) if r['status'] != 'retired']
    for r in rules:
        n = len(r['break']) if isinstance(r['break'], list) else 1
        key = r['id'].replace('UDF-INV-', '')
        choice = CHOICE.get(key, {})
        used.add(key)
        if (n > 1) != bool(choice) or n - len(choice) != 1 or any(k >= n for k in choice):
            bad.append('%s has %d breaks and %d lines in CHOICE' % (r['id'], n, len(choice)))
        for k in range(n):
            role, why = choice.get(k, ('only' if n == 1 else 'first', '-'))
            rows.append((r['id'], str(k), role, why))
    bad += ['%s is not a live rule' % k for k in CHOICE if k not in used]
    if bad:
        sys.exit('\n'.join(bad))
    with open(os.path.join(HERE, 'break-list.tsv'), 'w', encoding='utf-8', newline='\n') as f:
        f.write('id\telement\trole\twhy\n' + ''.join('\t'.join(x) + '\n' for x in rows))
    print(len(rows), 'breaks:', ', '.join('%s %d' % (w, sum(x[2] == w for x in rows)) for w in ('only', 'first', 'different', 'same')))


if __name__ == '__main__':
    main()
