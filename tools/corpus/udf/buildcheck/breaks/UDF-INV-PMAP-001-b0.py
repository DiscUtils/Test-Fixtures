ID = 'UDF-INV-PMAP-001'; ELEMENT = 0
BASE = 'UDF-PMAP-001-r0'; CHECKSUM = 'recompute'
EDITS = [dict(at='pmap:0', offset=4, size=2, value=lambda v: v.num('pd', 22, 2) + 1, old=lambda v: v.num('pd', 22, 2))]
# BOTH copies: the rule is about the content, so the reserve sequence's copy gets the same edits
EDITS += [dict(e, at='r' + e['at']) for e in EDITS if e['at'].split(':')[0].split('+')[0] in ('pvd', 'lvd', 'pd', 'pmap', 'vds')]
