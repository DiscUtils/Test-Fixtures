ID = 'UDF-INV-VAT-015'; ELEMENT = 0
BASE = 'UDF-VAT-296-r0'; CHECKSUM = 'recompute'
EDITS = [dict(at='vat', offset=1, size=1, value=0, old=b'*')]

def PREP(w):      # the trailer is the last 36 bytes of the VAT
    EDITS[0]['at'] = 'vat+%d' % (w.num('vatfe', 56, 8) - 36)
