"""What lets FSK continuous receive go on after a packet (exp50: it stops at one)? Clearing the interrupt flags, reading the buffer, SetRx again,
or another configuration. Packets counted over 1 s of a 23.5 ms period."""
import time
import numpy as np
from hackrf import HackRF
from sx import SX
from exp28_tx import F0
from exp50_fsk_rearm import setup, stats, runs
def trial(r, name, before=lambda: None, act=lambda: None, rx=(0xFF, 0xFF, 0xFF)):
    setup(r); before(); r.cmd("e", 1); r.x(0x82, *rx); t = time.time(); n = 0
    while time.time() - t < 1: time.sleep(.01); act(); n += 1
    print("%-42s packets %s of %.0f, status %02x, 6b8 %s" % (name, stats(r), (time.time() - t) / per, r.status(), r.rd(0x6B8).hex()), flush=True)
with SX() as r, HackRF() as h:
    r.init(F0); r.cmd("f", 8000000); w = np.r_[np.load("../captures/fsk_packet.npy"), np.zeros(40000)]; per = len(w) / 4e6; h.tx(F0, 20, w)
    clr = lambda: r.x(2, 3, 0xFF)
    trial(r, "nothing"); trial(r, "clear interrupts every 10 ms", act=clr); trial(r, "read buffer status", act=lambda: r.x(0x13, read=3))
    trial(r, "SetRx again every 10 ms", act=lambda: r.x(0x82, 0xFF, 0xFF, 0xFF)); trial(r, "all interrupts masked", before=lambda: r.x(8, 0, 0, 0, 0, 0, 0, 0, 0))
    trial(r, "variable length packet type", before=lambda: r.x(0x8C, 0, 64, 5, 32, 0, 1, 64, 1, 0)); trial(r, "8 bit sync, 8 bit detector", before=lambda: r.x(0x8C, 0, 64, 4, 8, 0, 0, 40, 1, 0))
    trial(r, "gain automatic but 0x089b=03", before=lambda: r.wr(0x89B, 3)); trial(r, "boosted gain 0x08ac=96", before=lambda: r.wr(0x8AC, 0x96)); r.wr(0x8AC, 0x94)
    d0 = None; setup(r); r.rx(); time.sleep(.1); A = np.array([list(r.rd(0x580, 0x340)) for _ in range(6)]); setup(r); h.stop(); r.rx(); time.sleep(.1); B = np.array([list(r.rd(0x580, 0x340)) for _ in range(6)])
    print("stuck receiver against a fresh one:", " ".join("%03x:%02x>%02x" % (0x580 + a, B[0, a], A[0, a]) for a in range(0x340) if np.ptp(A[:, a]) == 0 and np.ptp(B[:, a]) == 0 and A[0, a] != B[0, a]))
