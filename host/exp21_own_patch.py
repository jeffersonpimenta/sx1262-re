"""First change of our own in patch RAM: the version routine writes another character. Proves that modified code runs. Lost at reset."""
import time
from sx import SX
import patch
W = patch.semtech(); i = W.index(0x0EAFC9); assert W[i + 1] == 0x02CF0E, "version routine not found"
with SX() as r:
    for ch in (None, "X", "Q"):
        w = list(W)
        if ch: w[i] = 0x0EAF00 | (~ord(ch) & 0xFF)   # MOVE A,#ch : immediates are stored inverted
        r.init(); a = r.rd(0x320, 15); patch.load(r, w); time.sleep(.01); print("character", ch, a, "->", r.rd(0x320, 15), "status %02x errors %04x" % (r.status(), r.errors()))
    r.fsk(); r.freq(916e6); r.rx(); print("receive with the patch loaded: status %02x, %.1f dBm" % (r.status(), r.rssi()))
    r.init(); print("after reset", r.rd(0x320, 15))
