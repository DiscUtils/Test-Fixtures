ID = 'UDF-GRD-EA-024'
BASE = 'UDF-VAL-EA-011-r0'; CHECKSUM = 'recompute'
EDITS = [dict(at='ea:/node+24', offset=12, size=4, value=lambda v: v.num('ea:/node+24', 8, 4) - 23, old=32)]
SUBJECT = '/node'
