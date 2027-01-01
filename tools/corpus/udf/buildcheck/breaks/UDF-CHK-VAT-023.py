ID = 'UDF-CHK-VAT-023'
BASE = 'UDF-BASE-019-r0'; CHECKSUM = 'recompute'
EDITS = [dict(at='vat', offset=1, size=1, value=0, old=b'*')]

def PREP(w):      # the trailer is the last 36 bytes of the VAT
    EDITS[0]['at'] = 'vat+%d' % (w.num('vatfe', 56, 8) - 36)
