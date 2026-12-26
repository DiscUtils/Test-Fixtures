ID = 'UDF-INV-META-009'; ELEMENT = 0
BASE = 'UDF-META-012-r0'; CHECKSUM = 'recompute'
EDITS = [dict(at='pmap:1', offset=40, size=4, value=lambda v: v.num('pd', 192, 4))]
# BOTH copies: the rule is about the content, so the reserve sequence's copy gets the same edits
EDITS += [dict(e, at='r' + e['at']) for e in EDITS if e['at'].split(':')[0].split('+')[0] in ('pvd', 'lvd', 'pd', 'pmap', 'vds')]
