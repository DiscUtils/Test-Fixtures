ID = 'UDF-INV-PMAP-015'; ELEMENT = 0
BASE = 'UDF-PMAP-002-r0'; CHECKSUM = 'recompute'
EDITS = [dict(at='lvd', offset=268, size=4, value=1, old=2)]
# BOTH copies: the rule is about the content, so the reserve sequence's copy gets the same edits
EDITS += [dict(e, at='r' + e['at']) for e in EDITS if e['at'].split(':')[0].split('+')[0] in ('pvd', 'lvd', 'pd', 'pmap', 'vds')]
