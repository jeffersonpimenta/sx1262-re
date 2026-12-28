"""Workaround for the deaf FSK receiver (exp52): after each packet write 0x089f = 0, then 7, and stay in receive. Against restarting receive and against nothing,
for gaps of 10, 3 and 1 ms between packets of 12.5 ms, two rounds in opposite order. Payload checked. SPI at 8 MHz."""
import time
import numpy as np
from hackrf import HackRF
from sx import SX
from exp28_tx import F0
from exp50_fsk_rearm import setup, stats, MSG
from exp56_core import irq
def agc(r): r.wr(0x89F, 0); r.wr(0x89F, 7)
def restart(r): r.x(0xC1); r.x(0x82, 0xFF, 0xFF, 0xFF)
ACT = [("nothing", lambda r: None), ("0x089f 0, 7", agc), ("restart", restart)]
with SX() as r, HackRF() as h:
    r.init(F0); r.cmd("f", 8000000); y = np.load("../captures/fsk_packet.npy")
    for gap in (10, 3, 1):
        w = np.r_[y, np.zeros(int(gap * 4000))]; per = len(w) / 4e6; h.stop(); h.tx(F0, 20, w)
        for name, act in ACT + ACT[::-1]:
            setup(r); r.rx(); t = time.time(); good = n = 0
            while time.time() - t < 1.2:
                if irq(r) & 2:
                    r.x(2, 3, 0xFF); act(r); n += 1; b = r.x(0x13, read=3); good += r.x(0x1E, b[3], read=1 + len(MSG))[-len(MSG):] == MSG
            dt = time.time() - t; print("gap %4.1f ms %-12s received %2d of %.0f, payload right %2d, GetStats %s, status %02x" % (per * 1e3 - 12.5, name, n, dt / per, good, stats(r)[0], r.status()), flush=True)
    h.stop()
