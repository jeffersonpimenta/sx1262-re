"""Can the receiver be retuned by writing 0x088b to 0x088e during receive, without leaving it? A HackRF tone at a random place must show up there. Sweeps of 902 to 928 MHz
in 200 kHz steps, 0x08be read after each step; how far from the entry frequency does it still work, and what is lost against a proper SetRx on each step? SPI 8 MHz."""
import time
import numpy as np
from hackrf import HackRF
from sx import SX, frf
rng = np.random.default_rng(9); G = np.arange(902e6, 928e6, 200e3)
def sweep(r, hop):
    o = np.empty(len(G)); t = time.time()
    for i, f in enumerate(G):
        if hop: r.wr(0x88B, *frf(f))
        else: r.standby(); r.freq(f); r.x(0x82, 0xFF, 0xFF, 0xFF); time.sleep(.001)
        o[i] = min(r.rd(0x8BE)[0] for _ in range(3)) / -2
    return o, (time.time() - t) / len(G) * 1e3
with SX() as r, HackRF() as h:
    r.init(915e6); r.cmd("f", 8000000); r.fsk(bw=0x09); ok = {True: 0, False: 0}; n = 0; lv = []
    for _ in range(10):
        f = rng.uniform(903e6, 927e6); h.stop(); h.tx(f, 20, np.full(4096, .9, complex)); n += 1; line = "tone %.2f MHz:" % (f / 1e6); q = {}
        for hop in (True, False):
            r.standby(); r.freq(915e6); r.rx(); o, ms = sweep(r, hop); k = int(o.argmax()); good = abs(G[k] - f) < 3e5; ok[hop] += good; q[hop] = o; line += "  %s peak %.1f MHz %.1f dBm%s, rest %.1f, %.2f ms/step" % ("hop" if hop else "proper", G[k] / 1e6, o[k], "" if good else " WRONG", np.median(o), ms)
        k = int(np.abs(G - f).argmin()); lv.append(((f - 915e6) / 1e6, q[True][k] - q[False][k])); print(line, "| status %02x errors %04x" % (r.status(), r.errors()), flush=True)
    print("tone found at the right place: hop %d of %d, proper %d of %d" % (ok[True], n, ok[False], n)); print("hop minus proper, dB, by distance from 915 MHz:", "  ".join("%+.0f:%+.1f" % q for q in sorted(lv)))
    h.stop()
