"""Is the automatic gain the reason why FSK continuous receive goes deaf after a packet? Packets in 1.5 s with the gain fixed by 0x089f or 0x089c, against automatic,
at two signal levels; gain in use before and after. SPI at 8 MHz."""
import time
import numpy as np
from hackrf import HackRF
from sx import SX
from exp28_tx import F0
from exp50_fsk_rearm import setup, stats
with SX() as r, HackRF() as h:
    r.init(F0); r.cmd("f", 8000000); y = np.load("../captures/fsk_packet.npy"); w = np.r_[y, np.zeros(40000)]; per = len(w) / 4e6
    for amp in (1, .1):
        h.stop(); h.tx(F0, 20, w * amp)
        for name, a, v in (("automatic", 0x89F, 7), ("fixed maximum", 0x89F, 4), ("fixed minimum", 0x89F, 0), ("lower target", 0x89C, 2), ("automatic again", 0x89F, 7)):
            setup(r); old = r.rd(a)[0]; r.wr(a, v); r.rx(); t = time.time(); g = []
            while time.time() - t < 1.5: g.append(r.rd(0x8C0)[0]); time.sleep(.004)
            n = stats(r); dt = time.time() - t; r.standby(); r.wr(a, old); q = np.array(g); print("level x%.1f %-16s packets %s of %.0f | gain code first 0.1 s %s, last 0.5 s %s" % (amp, name, n, dt / per, sorted(set(g[:15])), sorted(set(g[-70:]))), flush=True)
    h.stop()
