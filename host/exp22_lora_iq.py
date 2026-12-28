"""Pin mode 0x44 in LoRa receive: is there I/Q as well, and at which rate? Tone on both sides."""
import numpy as np
from hackrf import HackRF
from sx import SX
from exp15_complex import parts, report
F0 = 916e6
with SX() as r, HackRF() as h:
    r.init(F0); r.cmd("f", 16000000)
    for name, bw in (("500", 6), ("250", 5), ("125", 4), ("62", 3)):
        r.standby(); r.lora(7, bw); r.rx()
        for tone in (43.3e3, -23.3e3):
            h.stop(); h.tx(F0 + tone, 25); d, f = r.logic(131072, 0x587, 0x44)
            try:
                I, Q, a, b, fs = parts(d, f); g = np.diff(np.flatnonzero(np.diff(I))); fr, im, sn = report(I + 1j * Q, fs)
                print("LoRa %s kHz tone %+.1f: clock %.2f MHz, step %s, line %+.1f kHz, image %.1f dB, status %02x" % (name, tone / 1e3, fs / 1e6, np.gcd.reduce(g) if len(g) else "-", fr / 1e3, im, r.status()))
            except (IndexError, ValueError) as e: print("LoRa", name, "no clock:", [(int(d[:, i].min()), int(d[:, i].max())) for i in range(3)])
