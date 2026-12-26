ID = 'UDF-INV-EA-033'; ELEMENT = 0
BASE = 'UDF-EA-026-r0'; CHECKSUM = 'recompute'
EDITS = [dict(at='ea:/node+24', offset=12, size=4, value=lambda v: v.num('ea:/node+24', 8, 4) - 23, old=32)]
SUBJECT = '/node'
