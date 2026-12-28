"""Speed of the scan by registers (exp78) in firmware: 902 to 928 MHz in 131 steps of 200 kHz, a tone at a random place, settling time from 200 us down to 0.
Right place, level against the slowest scan, and false peaks (more than 12 dB over the median away from the tone). Receive only."""
import numpy as np
from hackrf import HackRF
from sx import SX
rng = np.random.default_rng(10); G = 902e6 + 200e3 * np.arange(131); S = [400, 200, 100, 50, 30, 20, 10, 0]
with SX() as r, HackRF() as h:
    r.init(915e6); r.cmd("f", 8000000); r.fsk(bw=0x09); A = {s: [] for s in S}
    for _ in range(12):
        f = rng.uniform(903e6, 927e6); h.stop(); h.tx(f, 20, np.full(4096, .9, complex)); r.standby(); r.freq(915e6); r.rx(); near = np.abs(G - f) < 1e6; ref = None
        for s in S: o, t = r.scan(G[0], 200e3, 131, s, 3); k = int(o.argmax()); ref = o[near].max() if ref is None else ref; A[s].append((abs(G[k] - f) < 3e5, o[near].max() - ref, (o[~near] > np.median(o) + 12).sum(), t, np.median(o)))
    for s in S: a = np.array(A[s], float); print("settling %3d us: right place %2d of 12, level %+.1f dB (worst %+.1f), false peaks %d, floor %.1f dBm, sweep %.1f ms, %.0f MHz per second" % (s, a[:, 0].sum(), a[:, 1].mean(), a[:, 1].min(), a[:, 2].sum(), a[:, 4].mean(), a[:, 3].mean() * 1e3, 26 / a[:, 3].mean()))
    h.stop(); print("status %02x" % r.status())
