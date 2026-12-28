"""How far can the receiver be retuned by registers alone (exp78)? Receive is entered at many frequencies, then retuned to a tone at 917.3 MHz (HackRF). Tone level and level
1 MHz beside it, against a proper entry at 917.3 MHz. The tone must appear at its place and not beside it. Order shuffled, three rounds. Receive only."""
import time
import numpy as np
from hackrf import HackRF
from sx import SX, frf
FT = 917.3e6; E = np.array([430, 500, 600, 700, 760, 800, 830, 850, 870, 885, 900, 910, 917.3, 925, 935, 950, 970, 990, 1010, 1040, 1080, 1150, 1250, 1350]) * 1e6; rng = np.random.default_rng(14); D = {e: [] for e in E}
def lev(r, f): r.wr(0x88B, *frf(f)); time.sleep(.002); return np.median([r.rd(0x8BE)[0] for _ in range(9)]) / -2
with SX() as r, HackRF() as h:
    r.init(915e6); r.cmd("f", 11428571); r.fsk(bw=0x09); h.tx(FT, 20, np.full(4096, .9, complex))
    for _ in range(3):
        for e in rng.permutation(E):
            r.standby(); r.freq(e); r.rx(); cal = r.rd(0x8C8, 3).hex(); D[e].append((lev(r, FT), lev(r, FT + 1e6), lev(r, FT - 1e6), cal, r.status() >> 4 & 7))
    h.stop()
ref = np.median([x[0] for x in D[FT]])
for e in E: a = D[e]; t = [x[0] for x in a]; b = max(max(x[1], x[2]) for x in a); print("entered at %6.1f MHz (%+7.1f): tone %s dBm, beside at most %.1f, %s | calibration %s, mode %s" % (e / 1e6, (FT - e) / 1e6, " ".join("%.1f" % x for x in t), b, "ok" if min(t) > ref - 2 and b < ref - 10 else "NOT ok", a[0][3], sorted({x[4] for x in a})))
