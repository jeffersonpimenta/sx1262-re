"""Load Semtech's patch. What do 0x4000-0x9fff read with the patch window open and closed, before and after?"""
import collections, time
from sx import SX
import patch
W = patch.semtech(); print(len(W), "words")
def look(r, name):
    for on in (0, 1):
        patch.window(r, on); o = []
        for a in (0x0000, 0x1000, 0x4000, 0x6000, 0x8000, 0x8100, 0x8182, 0x9000, 0xA000): o.append("%04x:%s" % (a, r.rd(a, 8).hex()))
        print(name, "window", on, "status %02x" % r.status(), " ".join(o))
    patch.window(r, 0)
with SX() as r:
    r.init(); print("0610 =", r.rd(0x610, 1).hex(), "version", r.rd(0x320, 16)); look(r, "before")
    patch.load(r, W); time.sleep(.01)
    print("after load: status %02x errors %04x version" % (r.status(), r.errors()), r.rd(0x320, 16)); look(r, "after")
    patch.window(r, 1)
    for a in (0x8000, 0x801E, 0x8037): print("%04x single reads" % a, [r.rd(a + i, 4).hex() for i in range(6)], "expected", ["%06x" % w for w in W[a - 0x8000:a - 0x8000 + 6]])
    patch.window(r, 0)
