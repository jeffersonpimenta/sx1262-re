"""FM broadcast through the SX1262's I/Q, far below its 150 MHz limit: search every channel for the 19 kHz stereo pilot. Passive.
Control: the same detector at false pilot frequencies."""
import time
import numpy as np
from sx import SX
FS = 250e3; N = 1 << 16; t0 = time.time(); G = np.array([19e3, 17.3e3, 18.1e3, 19.9e3, 20.7e3])
def score(z):
    d = np.angle(z[1:] * np.conj(z[:-1])); d = d - d.mean(); P = np.abs(np.fft.rfft(d * np.hanning(len(d)))) ** 2; q = np.fft.rfftfreq(len(d), 1 / FS); b = np.median(P[(q > 16.5e3) & (q < 21.5e3)])
    return [10 * np.log10(P[np.abs(q - g) < 8].max() / b) for g in G]
with SX() as r:
    r.init(916e6); r.cmd("f", 16000000); r.fsk(bw=0x0B); r.wr(0x8AC, 0x96); R = []
    for f in np.arange(87.9e6, 108e6, 2e5):
        r.standby(); r.freq(f); r.x(0x82, 0xFF, 0xFF, 0xFF); time.sleep(.003); z, _ = r.stream(N, 64); R.append((f / 1e6, *score(z)))
    R = np.array(R); ctl = R[:, 2:].max(); print("%.0f s. false pilots: at most %.1f dB in %d tries" % (time.time() - t0, ctl, R[:, 2:].size)); o = R[np.argsort(-R[:, 1])]
    print("19 kHz pilot, best channels:", " ".join("%.1f:%.1f" % (x[0], x[1]) for x in o[:12]))
    f = o[0, 0] * 1e6; r.standby(); r.freq(f); r.x(0x82, 0xFF, 0xFF, 0xFF); time.sleep(.003); z, st = r.stream(int(FS * 8), 64); np.save("../captures/exp26_best.npy", z.astype(np.complex64)); print("8 s at %.1f MHz:" % (f / 1e6), np.round(score(z), 1).tolist(), st)
