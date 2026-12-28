"""Search for manual gain control: each bit of 0x0890 to 0x08bd (digital part only) flipped in FSK receive, with a strong tone and with none;
which ones move the gain in use (0x08bf, 0x08c0) or the power reading 0x08be? The register is restored after every flip. The radio only receives."""
import time
import numpy as np
from hackrf import HackRF
from sx import SX
F0 = 916e6
def look(r, n=6): x = np.array([list(r.rd(0x8BE, 3)) for _ in range(n)]); return np.median(x, 0).astype(int)
with SX() as r, HackRF() as h:
    r.init(F0); r.cmd("f", 16000000); r.fsk(); res = {}
    for tone in (30, None):
        h.stop()
        if tone is not None: h.tx(F0 + 20e3, tone)
        r.standby(); r.rx(); b = look(r, 30); print("tone gain %s: baseline be/bf/c0 %s" % (tone, b.tolist()), flush=True); again = 0
        for a in range(0x890, 0x8BE):
            v0 = r.rd(a)[0]
            for k in range(8):
                r.wr(a, v0 ^ 1 << k); back = r.rd(a)[0]
                if back == v0: continue
                time.sleep(.002); x = look(r); r.wr(a, v0); time.sleep(.002); y = look(r)
                if np.abs(y - b).max() > 12 or r.status() >> 4 & 7 != 5: again += 1; r.standby(); r.rx(); y = look(r)
                if abs(x[1] - b[1]) > 4 or abs(x[2] - b[2]) > 4 or abs(x[0] - b[0]) > (6 if tone else 30): res.setdefault((a, k), {})[tone] = (v0, x.tolist(), y.tolist())
        print("receive restarted %d times" % again)
    for (a, k), d in sorted(res.items()): print("%03x bit %d (was %02x):" % (a, k, next(iter(d.values()))[0]), " | ".join("%s -> %s, restored %s" % ("strong" if t else "none", x, y) for t, (_, x, y) in d.items()))
    print("status %02x errors %04x" % (r.status(), r.errors()))
