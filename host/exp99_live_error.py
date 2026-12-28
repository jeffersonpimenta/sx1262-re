"""When does the frequency error 0x076b become valid, and does it follow a drift inside the packet? The recorded packet (SF7, 125 kHz) at offsets of -8, 0 and +8 kHz, and at 0 with a
drift of +/-600 Hz spread over the payload. 0x076b to 0x076f and the state 0x0773 are read in a tight loop; times count from the state becoming 5 (start of header and payload)."""
import time
import numpy as np
from hackrf import HackRF
from sx import SX
from exp28_tx import F0
from exp47_replay import listen, FILE
y = np.load(FILE); t = np.arange(len(y)) / 4e6; P0 = 13.5e-3; TE = t[-1]
with SX() as r, HackRF() as h:
    r.init(F0); r.cmd("f", 8000000); listen(r)
    for off, dr in ((-8e3, 0), (0, 0), (8e3, 0), (0, 600), (0, -600)):
        f = off + dr * np.clip((t - P0) / (TE - P0), 0, 1); h.tx(F0, 22, np.r_[y * np.exp(2j * np.pi * np.cumsum(f) / 4e6), np.zeros(80000)]); time.sleep(.1); E = []; a = time.time(); last = 0; t5 = None
        while time.time() - a < 5:
            b = r.rd(0x76B, 9); now = time.perf_counter(); s = b[8]
            if s == 5 and last != 5: t5 = now
            v = (b[0] & 15) << 16 | b[1] << 8 | b[2]; v -= 2**20 * (v >> 19)
            if t5 is not None: E.append(((now - t5) * 1e3, s, -v * 125e3 / 2**20, b[4]))
            last = s
        h.stop(); E = np.array(E); o = []
        for lo, hi in ((0, 2), (2, 5), (5, 10), (10, 15), (15, 20), (20, 25), (25, 30), (30, 36), (36, 44), (44, 60)):
            m = (E[:, 0] >= lo) & (E[:, 0] < hi); o.append("%d-%d: %.0f (%.0f to %.0f)" % (lo, hi, np.median(E[m, 2]), *np.percentile(E[m, 2], (10, 90))) if m.sum() > 3 else "%d-%d: -" % (lo, hi))
        print("offset %+.0f Hz, drift %+.0f Hz, %d reads. Hz by ms after payload start:\n   %s" % (off, dr, len(E), "  ".join(o)), flush=True)
