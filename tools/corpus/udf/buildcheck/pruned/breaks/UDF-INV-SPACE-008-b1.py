ID = 'UDF-INV-SPACE-008'; ELEMENT = 1
BASE = 'UDF-SPACE-016-r0'; CHECKSUM = 'recompute'
EDITS = [dict(at='use', offset=40, size=4, value=lambda v: v.num('use', 40) - 1)]
def count_zero(v):
    v.put('lvidfree', 0, bytes(4))
    v.seal('lvid')
ENTRIES = {1: dict(state=count_zero)}         # depends_on: statfs counts the table when the LVID free count is 0
