ID = 'UDF-INV-FSD-006'; ELEMENT = 0
BASE = 'UDF-FSD-001-r0'; CHECKSUM = 'recompute'
EDITS = [dict(at='lvd', offset=252, size=4, value=0x7FFFFFF0)]
# BOTH copies: the rule is about the content, so the reserve sequence's copy gets the same edits
EDITS += [dict(e, at='r' + e['at']) for e in EDITS if e['at'].split(':')[0].split('+')[0] in ('pvd', 'lvd', 'pd', 'pmap', 'vds')]
