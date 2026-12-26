ID = 'UDF-INV-META-024'; ELEMENT = 0
BASE = 'UDF-META-001-r0'; CHECKSUM = 'recompute'
EDITS = [dict(at='pmap:1', offset=58, size=1, value=lambda v: v.num('pmap:1', 58, 1) | 0x01),
         dict(at='pmap:1', offset=44, size=4, value=0xFFFFFFFF)]
# BOTH copies: the rule is about the content, so the reserve sequence's copy gets the same edits
EDITS += [dict(e, at='r' + e['at']) for e in EDITS if e['at'].split(':')[0].split('+')[0] in ('pvd', 'lvd', 'pd', 'pmap', 'vds')]
