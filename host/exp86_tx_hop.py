"""The transmit side of exp84: does a write to 0x088b to 0x088e move the carrier during a LoRa packet sent by the SX1262 itself? One packet of 52 ms at -9 dBm, 920 MHz,
+400 kHz written after about 30 ms. HackRF: frequency of the signal against time. Within the agreed limits (915 to 928 MHz, at most 0.2 s)."""
import time
import numpy as np
from hackrf import HackRF
from sx import SX, frf
from exp28_tx import F0, FS, record, active
from exp47_replay import MSG
with SX() as r, HackRF(fs=FS) as h:
    r.init(F0); r.cmd("f", 8000000)
    for jump in (0, 4e5):
        r.tx_setup(F0); r.lora(7, 4); r.x(0x8C, 0, 8, 0, len(MSG), 1, 0); r.x(0x95, 2, 2, 0, 1); r.x(0x8E, 0xF7, 4); r.x(0x8F, 0, 0); r.x(0x0E, 0, *MSG); r.x(2, 3, 0xFF); r.x(8, 2, 1, 0, 0, 0, 0, 0, 0)
        def go():
            r.x(0x83, 0, 0x25, 0x80); time.sleep(.028); r.wr(0x88B, *frf(F0 + jump)); time.sleep(.12); i = r.x(0x12, read=3).hex(); r.standby(); return i
        o = {}
        import threading
        t = threading.Thread(target=lambda: o.update(z=h.rx(919.3e6, int(.6 * FS), 24, 20))); t.start(); time.sleep(.28); irq = go(); t.join(); z = o["z"]; B = 4096; q = len(z) // B; S = np.abs(np.fft.fft(z[:q * B].reshape(q, B) * np.hanning(B), axis=1)) ** 2; f = np.fft.fftfreq(B, 1 / FS) + 919.3e6 - F0; use = np.abs(f + 7e5) > 3e4; S[:, ~use] = 0; band = lambda c: S[:, np.abs(f - c) < 7e4].sum(1); a, b = band(4e3), band(4.04e5); nf = np.median(a) ; on = np.flatnonzero((a > 20 * nf) | (b > 20 * nf)); d = 10 * np.log10(a[on] / b[on])
        print("jump %+.0f kHz: irq %s, on air %.1f ms; at 920.0 for %.1f ms, at 920.4 for %.1f ms, order %s; level %.1f and %.1f dB" % (jump / 1e3, irq, len(on) * B / FS * 1e3, (d > 6).sum() * B / FS * 1e3, (d < -6).sum() * B / FS * 1e3, "".join("0" if x > 6 else "4" if x < -6 else "?" for x in d), 10 * np.log10(np.median(a[on][d > 6])) if (d > 6).any() else 0, 10 * np.log10(np.median(b[on][d < -6])) if (d < -6).any() else 0), flush=True)
