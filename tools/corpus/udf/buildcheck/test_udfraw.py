#!/usr/bin/env python3
"""Test of the image!name locators of udfraw.Image and of buildcheck.check: python3 -I test_udfraw.py (no image, no VM)."""
import os
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.dont_write_bytecode = True
import buildcheck  # noqa: E402


def image(value):
    """300 blocks of 512 bytes: an anchor at 256 whose byte 20 (main extent location) is `value`."""
    d = bytearray(300 * 512)
    a = 256 * 512
    d[a:a + 2], d[a + 12:a + 14], d[a + 20] = b'\2\0', b'\0\1', value
    d[a + 4] = sum(d[a:a + 16]) & 0xFF
    return bytes(d)


with tempfile.TemporaryDirectory() as folder:
    for name, value in (('img', 7), ('b', 9)):
        with open(os.path.join(folder, name + '.img'), 'wb') as f:
            f.write(image(value))

    def run(*checks):
        return buildcheck.check(folder, checks, {})[0]
    def at20(loc):
        return lambda i: i.get(loc)[20]
    assert run(('avdp', 20, 1, 7), ('b!avdp', 20, 1, 9)) == 'made'
    assert run(('b!avdp', 20, 1, at20('b!avdp')), ('avdp', 20, 1, at20('avdp'))) == 'made'      # its own image, by name and without
    assert run(('b!avdp', 20, 1, at20('img!avdp'))) == 'not-made'                               # the other image is really read
    assert run(('avdp', 20, 1, at20('b!avdp'))) == 'not-made'
    assert run(('avdp', 20, 1, at20('c!avdp'))) == 'not-made'                                   # no such image
    try:
        run(('avdp', 20, 1, at20('b!nonsense')))
    except ValueError:
        pass
    else:
        sys.exit('an unknown locator was not reported')
print('test_udfraw: ok')
