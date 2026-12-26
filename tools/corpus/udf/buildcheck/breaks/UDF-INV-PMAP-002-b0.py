ID = 'UDF-INV-PMAP-002'; ELEMENT = 0
BASE = 'UDF-PMAP-001-r0'; CHECKSUM = 'recompute'
EDITS = [dict(at='pmap:0', offset=0, size=1, value=3, old=1)]
# BOTH copies: the rule is about the content, so the reserve sequence's copy gets the same edits
EDITS += [dict(e, at='r' + e['at']) for e in EDITS if e['at'].split(':')[0].split('+')[0] in ('pvd', 'lvd', 'pd', 'pmap', 'vds')]
