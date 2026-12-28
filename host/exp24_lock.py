"""Where does the synthesizer really tune? The harmonics of the board's own 32 MHz reference are test signals: tuned to k * 16 MHz + d, the line must
appear at -d in the I/Q stream. Two offsets, both must fit within 300 Hz (same reference, so there is no ppm error). Nobody transmits."""
import time
import numpy as np
from sx import SX
OFFS = (61e3, -47e3); ok, weak = [], []; t0 = time.time()
with SX() as r:
    r.init(916e6); r.cmd("f", 16000000); r.fsk(bw=0x0A); FS = 5e5; N = 1 << 14; w = np.hanning(N); q = np.fft.fftfreq(N, 1 / FS)
    for k in range(3, 100):
        f = k * 16e6; hit = []
        for d in OFFS:
            r.standby(); r.freq(f + d); r.x(0x82, 0xFF, 0xFF, 0xFF); time.sleep(.003); z, _ = r.stream(4 * N, 32)
            p = sum(np.abs(np.fft.fft(z[i * N:(i + 1) * N] * w)) ** 2 for i in range(4)); m = (np.abs(q) < 110e3) & (np.abs(q) > 2e3); near = np.abs(q + d) < 300; snr = 10 * np.log10(p[near].max() / np.median(p[m])); best = q[m][np.argmax(p[m])]; hit.append((snr, abs(best + d) < 300))
        s = min(h[0] for h in hit); (ok if all(h[1] for h in hit) and s > 12 else weak).append((k * 16, round(s, 1)))
        if r.status() >> 4 & 7 != 5: print("not in receive at", k * 16); r.init(916e6); r.cmd("f", 16000000); r.fsk(bw=0x0A)
print("line follows the tuning, MHz (dB over noise):", " ".join("%d(%d)" % x for x in ok)); print("no clear line:", " ".join("%d(%d)" % x for x in weak)); print("%.0f s" % (time.time() - t0))
