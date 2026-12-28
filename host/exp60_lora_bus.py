"""Test bus (0x0587, always with bit 6 set) in LoRa receive: does any pin carry something of the demodulator? Activity of DIO1, BUSY and MISO for each value,
with packets, with noise only. Interrupts are masked, so DIO1 has no normal function. Receive only."""
import numpy as np
from hackrf import HackRF
from sx import SX
from exp28_tx import F0
from exp47_replay import listen, FILE
def desc(d, fs):
    o = []
    for p, n in enumerate(("DIO1", "BUSY", "MISO")):
        x = d[:, p].astype(int); j = np.flatnonzero(np.diff(x)); o.append((n, x.mean(), len(j) / len(x) * fs / 1e6, float(np.std(np.diff(j)) / np.mean(np.diff(j))) if len(j) > 8 else 0.))
    return o
with SX() as r, HackRF() as h:
    r.init(F0); r.cmd("f", 8000000); w = np.r_[np.load(FILE), np.zeros(4000)]; D = {}
    for kind in ("noise", "packets"):
        h.stop()
        if kind == "packets": h.tx(F0, 20, w)
        listen(r); r.x(8, 0, 0, 0, 0, 0, 0, 0, 0)
        for v in range(0x40, 0x50):
            a = [r.logic(131072, 0x587, v) for _ in range(3)]; D[kind, v] = [desc(*x) for x in a]
        print(kind, "done, status %02x" % r.status(), flush=True)
    h.stop()
for v in range(0x40, 0x50):
    print("%02x " % v + " | ".join("%s %s" % (k, "  ".join("%s %.2f high %.3f M/s irr %.2f" % (D[k, v][0][p][0], *np.mean([[y for y in s[p][1:]] for s in D[k, v]], 0)) for p in range(3))) for k in ("noise", "packets")))
