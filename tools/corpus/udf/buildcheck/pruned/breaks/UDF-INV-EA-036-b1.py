ID = 'UDF-INV-EA-036'; ELEMENT = 1
BASE = 'UDF-EA-022-r0'; CHECKSUM = 'recompute'
# the record says the base holds 0x0000000F; its recipe writes 0x2D (record-faults.tsv)
EDITS = [dict(at='ea:/f+24', offset=16, size=4, value=lambda v: v.num('ea:/f+24', 16, 4) | 0x10, old=0x2D)]
SUBJECT = '/f'
