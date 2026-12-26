ID = 'UDF-INV-VDS-019'; ELEMENT = 0
BASE = 'UDF-VDS-001-r0'; CHECKSUM = 'recompute'
EDITS = [dict(at='lvd', offset=264, size=4, value=32000)]
# BOTH copies: the rule is about the content, so the reserve sequence's copy gets the same edits
EDITS += [dict(e, at='r' + e['at']) for e in EDITS if e['at'].split(':')[0].split('+')[0] in ('pvd', 'lvd', 'pd', 'pmap', 'vds')]
