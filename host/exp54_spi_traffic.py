"""Wrong command replies while packets arrive: impossible interrupt flags (timeout, in continuous receive without one) per 1000 reads, 16 against 8 and 4 MHz SPI clock."""
import numpy as np
from hackrf import HackRF
from sx import SX
from exp28_tx import F0
from exp50_fsk_rearm import setup
from exp47_replay import listen, FILE
with SX() as r, HackRF() as h:
    r.init(F0); r.cmd("f", 16000000)
    for kind, wave, prep in (("FSK packets", np.load("../captures/fsk_packet.npy"), setup), ("LoRa packets", np.load(FILE), listen)):
        h.stop(); h.tx(F0, 20, np.r_[wave, np.zeros(40000)])
        for hz in (16000000, 8000000, 4000000, 16000000, 8000000):
            r.cmd("f", hz); prep(r); r.rx(); bad = 0; seen = {}
            for i in range(1500):
                x = r.x(0x12, read=3); v = int.from_bytes(x[2:], "big")
                if v & ~0x01FE or x[0] != x[1]: bad += 1; seen[x.hex()] = seen.get(x.hex(), 0) + 1
                if i % 40 == 39: r.x(2, 3, 0xFF); (r.x(0xC1), r.x(0x82, 0xFF, 0xFF, 0xFF)) if prep is setup else None
            print("%-12s %2d MHz: %d of 1500 replies impossible %s" % (kind, hz / 1e6, bad, dict(sorted(seen.items(), key=lambda q: -q[1])[:4])), flush=True)
    h.stop()
