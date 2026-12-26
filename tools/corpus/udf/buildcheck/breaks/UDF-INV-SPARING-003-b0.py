ID = 'UDF-INV-SPARING-003'; ELEMENT = 0
BASE = 'UDF-SPARING-001-r0'; CHECKSUM = 'recompute'
EDITS = [dict(at='pmap:0', offset=44, size=4, value=2049, old=312)]
# BOTH copies: the rule is about the content, so the reserve sequence's copy gets the same edits
EDITS += [dict(e, at='r' + e['at']) for e in EDITS if e['at'].split(':')[0].split('+')[0] in ('pvd', 'lvd', 'pd', 'pmap', 'vds')]
