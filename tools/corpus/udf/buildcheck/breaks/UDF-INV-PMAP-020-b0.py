ID = 'UDF-INV-PMAP-020'; ELEMENT = 0
BASE = 'UDF-PMAP-001-r0'; CHECKSUM = 'recompute'
nsr = b'+NSR03' + bytes(17)
EDITS = [dict(at='pd', offset=25, size=23, value=b'+CD001' + bytes(17), old=nsr),
         dict(at='rpd', offset=25, size=23, value=b'+CD001' + bytes(17), old=nsr)]
