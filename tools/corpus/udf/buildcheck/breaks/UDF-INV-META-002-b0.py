ID = 'UDF-INV-META-002'; ELEMENT = 0
BASE = 'UDF-META-012-r0'; CHECKSUM = 'recompute'
EDITS = [dict(at='pmap:1', offset=40, size=4, value=0),
         dict(at='pmap:1', offset=44, size=4, value=0)]
# BOTH copies: the rule is about the content, so the reserve sequence's copy gets the same edits
EDITS += [dict(e, at='r' + e['at']) for e in EDITS if e['at'].split(':')[0].split('+')[0] in ('pvd', 'lvd', 'pd', 'pmap', 'vds')]
