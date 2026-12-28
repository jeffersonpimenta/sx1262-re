"""Structure of the 0x0587 = 0x04 streams: frame length, bit positions, and which pairs make a complex signal. Tone +100 kHz, then -100 kHz."""
import numpy as np
from hackrf import HackRF
from sx import SX
from exp11_iq import bits, F0, NS
D = {}
with SX() as r, HackRF() as h:
    r.init(F0); r.cmd("f", 16000000); r.fsk(); r.rx()
    for t in (100e3, -100e3):
        h.stop(); h.tx(F0 + t, 30); d, f = r.logic(NS, 0x587, 4); D[t] = (bits(d), f); np.save("../captures/exp12_%+d.npy" % (t / 1e3), d)
b, f = D[100e3]; n = len(b)
for i, name in ((0, "DIO1"), (1, "MISO")):
    x = b[:, i]; y = x - x.mean(); ac = np.fft.irfft(np.abs(np.fft.rfft(y, 2 * n)) ** 2)[:200]; ac /= ac[0]
    top = np.argsort(-np.abs(ac[1:]))[:12] + 1; print(name, "ones %.3f" % ((x.mean() + 1) / 2), "autocorrelation", [(int(k), round(float(ac[k]), 2)) for k in top])
    for M in (2, 4, 8, 16, 32): print("   mean by position mod %d" % M, np.round([x[k::M].mean() for k in range(M)], 2).tolist() if M <= 16 else "")
    print("   first bits", "".join("1" if v > 0 else "0" for v in x[:128]))
def amp(x, fs, f0):
    m = np.arange(len(x)); w = np.hanning(len(x)); w /= w.sum(); return (((x - x.mean()) * w) * np.exp(-2j * np.pi * f0 / fs * m)).sum()
fs = 16e6
for t, (b, _) in D.items():
    x = b[:, 1]; p = np.abs(np.fft.rfft((x - x.mean()) * np.hanning(len(x)))) ** 2; q = np.fft.rfftfreq(len(x), 1 / fs); m = (q > 9e4) & (q < 1.1e5); f0 = q[m][np.argmax(p[m])]
    print("tone %+.0f: MISO line at %.1f kHz" % (t, f0 / 1e3))
    for M in (2, 4, 8, 16):
        for i, name in ((1, "MISO"), (0, "DIO1")):
            a = [amp(b[k::M, i], fs / M, f0) * np.exp(-2j * np.pi * f0 * k / fs) for k in range(M)]; ref = a[int(np.argmax(np.abs(a)))]
            print("   %s mod %2d" % (name, M), " ".join("%.3f<%+4.0f" % (abs(z), np.degrees(np.angle(z / ref))) for z in a))
