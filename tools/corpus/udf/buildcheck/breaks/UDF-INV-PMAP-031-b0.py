ID = 'UDF-INV-PMAP-031'; ELEMENT = 0
BASE = 'UDF-PMAP-013-r0'; CHECKSUM = 'recompute'
EDITS = [dict(at='lvd+440', offset=0, size=64, value=lambda v: v.get('lvd')[446:510]),
         dict(at='lvd', offset=264, size=4, value=64, old=70),
         dict(at='lvd', offset=268, size=4, value=1, old=2),
         dict(at='lvd', offset=10, size=2, value=424 + 64)]
# BOTH copies: the rule is about the content, so the reserve sequence's copy gets the same edits
EDITS += [dict(e, at='r' + e['at']) for e in EDITS if e['at'].split(':')[0].split('+')[0] in ('pvd', 'lvd', 'pd', 'pmap', 'vds')]
