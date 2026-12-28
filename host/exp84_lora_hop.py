"""Does live retuning work inside a LoRa packet? The HackRF plays the recorded packet (exp47) with a carrier jump of +400 kHz in the middle of the payload. The receiver
writes the new frequency word when the payload has run for the same time (state register 0x0773). Controls: no jump written; jump written but none sent. SPI 11.43 MHz."""
import time
import numpy as np
from hackrf import HackRF
from sx import SX, frf
from exp28_tx import F0
from exp47_replay import listen, stats, FILE
y = np.load(FILE); n = len(y); J = 4e5; t = np.arange(n) / 4e6
def wave(cut):
    ph = np.where(np.arange(n) < cut, 0, 2 * np.pi * J * (t - cut / 4e6)); return np.r_[y * np.exp(1j * ph), np.zeros(80000)]
with SX() as r, HackRF() as h:
    r.init(F0); r.cmd("f", 8000000); start = 2000 + 0; print("packet %.1f ms" % (n / 4e3))
    for name, sent, write in (("no jump, none written", False, False), ("jump sent, none written", True, False), ("jump written, none sent", False, True), ("both", True, True)):
        h.stop(); cut = int(35e-3 * 4e6); h.tx(F0, 20, wave(cut) if sent else np.r_[y, np.zeros(80000)]); listen(r); good = bad = k = 0; late = []; t0 = time.time()
        while time.time() - t0 < 9:
            r.wr(0x88B, *frf(F0)); r.x(2, 3, 0xFF)
            while r.rd(0x773)[0] == 5: pass
            e = time.time() + .3
            while r.rd(0x773)[0] != 5 and time.time() < e: pass
            a = time.perf_counter()             # payload starts about 12.5 ms after the packet
            if write:
                while time.perf_counter() - a < 22.0e-3: pass
                r.wr(0x88B, *frf(F0 + J)); late.append((time.perf_counter() - a) * 1e3)
            e = time.time() + .08; f = 0
            while time.time() < e and not f & 2: f = r.x(0x12, read=3)[3]
            k += 1; good += bool(f & 2 and not f & 0x40); bad += bool(f & 0x40)
        print("%-26s %3d packets: %3d good, %3d with CRC error%s" % (name, k, good, bad, ", written %.1f +/- %.2f ms into the payload" % (np.mean(late), np.std(late)) if late else ""), flush=True)
    h.stop()
