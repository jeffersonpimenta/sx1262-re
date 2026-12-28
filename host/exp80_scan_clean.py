"""Are the false peaks of the scan (exp79) lines of the SPI clock? Prediction: they sit at multiples of the clock and move with it; taking the lower of two clocks removes them.
Without any transmitter, then with a tone that must stay. Receive only."""
import numpy as np
from hackrf import HackRF
from sx import SX
import iq
with SX() as r:
    r.init(915e6); r.cmd("f", 8000000); r.fsk(bw=0x09); r.rx(); G = 902e6 + 200e3 * np.arange(131)
    for hz in (4000000, 8000000, 10000000, 16000000):
        r.cmd("f", hz); o = np.median([r.scan(G[0], 200e3, 131, 10, 3)[0] for _ in range(15)], 0); k = np.flatnonzero(o > np.median(o) + 8); print("SPI %4.1f MHz: floor %.1f dBm, peaks at MHz: %s" % (hz / 1e6, np.median(o), " ".join("%.1f(%.0f)" % (G[i] / 1e6, o[i]) for i in k[:16])), flush=True)
    g, o = iq.scan(r, 915e6, 26e6, 15); m = np.median(o, 0); print("lower of two clocks: floor %.1f, peaks %s" % (np.median(m), [(round(g[i] / 1e6, 1), m[i]) for i in np.flatnonzero(m > np.median(m) + 8)]))
    with HackRF() as h:
        for f in (912.05e6, 920.0e6, 917.3e6): h.tx(f, 20, np.full(4096, .9, complex)); g, o = iq.scan(r, 915e6, 26e6, 5); m = np.median(o, 0); print("tone %.2f MHz: peaks %s" % (f / 1e6, [(round(g[i] / 1e6, 1), m[i]) for i in np.flatnonzero(m > np.median(m) + 8)])); h.stop()
