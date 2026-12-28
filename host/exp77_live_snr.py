"""Prediction from exp76: 0x0795 is the signal to noise ratio live, signed, in quarters of a dB. Read while packets run (state 0x0773 = 2, 3 or 5 just before and after),
against SnrPkt of GetPacketStatus for the same packets; they must agree within 1 dB at every level. Antenna isolated, levels shuffled."""
import time
import numpy as np
from hackrf import HackRF
from sx import SX
from exp28_tx import F0
from exp47_replay import listen, FILE
y = np.load(FILE); rng = np.random.default_rng(5); LV = [(30, 0), (24, 0), (20, 0), (14, 0), (10, 0), (6, 0), (4, 0), (0, 0), (0, -2)]; s8 = lambda v: v - 256 * (v > 127)
with SX() as r, HackRF() as h:
    r.init(F0); r.cmd("f", 8000000); R = {}
    for l in [LV[i] for i in rng.permutation(len(LV))]:
        h.stop(); h.tx(F0, l[0], np.r_[y * 10 ** (l[1] / 20), np.zeros(60000)]); listen(r); r.wr(0x8AC, 0x96); r.cmd("e", 0); t = time.time(); live = {2: [], 3: [], 5: []}; pk = []
        while time.time() - t < 3.2:
            a = r.rd(0x773)[0]; v = r.rd(0x795)[0]; b = r.rd(0x773)[0]
            if a == b and a in live: live[a].append(s8(v) / 4)
            if r.x(0x12, read=3)[3] & 2: r.x(2, 3, 0xFF); q = r.x(0x14, read=4); pk.append(s8(q[3]) / 4)
        R[l] = (live, pk); r.wr(0x8AC, 0x94)
    r.cmd("e", 1); h.stop()
d = []
for l in LV:
    live, pk = R[l]; m = {k: np.median(v) if len(v) > 5 else np.nan for k, v in live.items()}; ref = np.median(pk) if pk else np.nan; d.append([m[k] - ref for k in (2, 3, 5)]); print("level %d%+d dB: %2d packets, SnrPkt %5.1f (%.1f to %.1f) | 0x0795 in preamble %5.1f, sync %5.1f, payload %5.1f dB, spread in payload %.1f" % (*l, len(pk), ref, min(pk or [0]), max(pk or [0]), m[2], m[3], m[5], np.std(live[5]) if live[5] else np.nan))
d = np.array(d); print("difference to SnrPkt, mean and largest: " + ", ".join("%s %+.2f / %.2f" % (n, np.nanmean(d[:, i]), np.nanmax(np.abs(d[:, i]))) for i, n in enumerate(("preamble", "sync", "payload"))))
