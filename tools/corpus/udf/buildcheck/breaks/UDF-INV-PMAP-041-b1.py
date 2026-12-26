ID = 'UDF-INV-PMAP-041'; ELEMENT = 1
BASE = 'UDF-SPACE-001-r0'; CHECKSUM = 'recompute'
EDITS = [dict(at='pd', offset=68, size=4, value=lambda v: v.num('pd', 192))]
WRITE = [['write', '/new', 0, 3000]]
# BOTH copies: the rule is about the content, so the reserve sequence's copy gets the same edits
EDITS += [dict(e, at='r' + e['at']) for e in EDITS if e['at'].split(':')[0].split('+')[0] in ('pvd', 'lvd', 'pd', 'pmap', 'vds')]
