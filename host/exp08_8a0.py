"""0x08a0 bit 7 makes 0x08bf and 0x08c0 move in FSK receive. What are they? HackRF tone at several offsets and levels; the radio only receives."""
import numpy as np
from hackrf import HackRF
from sx import SX
F0 = 916e6; N = 16384
def pk(x, f):
    x = x - x.mean()
    if not np.any(x): return "const"
    p = np.abs(np.fft.fft(x * np.hanning(N))) ** 2; k = int(np.argmax(p)); return "%5.0fx@%+7.0f" % (p[k] / np.median(p), np.fft.fftfreq(N, 1 / f)[k])
with SX() as r, HackRF() as h:
    r.init(F0); r.cmd("f", 16000000); r.fsk(); r.rx(); o = r.rd(0x8A0)[0]
    print("0890-08c3 in receive", r.rd(0x890, 0x34).hex())
    for v in [o] + [o ^ 1 << b for b in range(8)] + [o | 0x80 | x for x in (0x0F, 0x20, 0x40, 0x60)]:
        r.wr(0x8A0, v); d, f = r.capture(0x8BE, 4, 2000); print("8a0=%02x reads %02x" % (v, r.rd(0x8A0)[0]), [(len(set(d[:, i])), int(d[:, i].min()), int(d[:, i].max())) for i in range(4)])
    r.wr(0x8A0, o | 0x80)
    for tone, g in ((None, 0), (0, 20), (3e3, 20), (10e3, 20), (20e3, 20), (30e3, 20), (-20e3, 20), (20e3, 30), (20e3, 5)):
        h.stop()
        if tone is not None: h.tx(F0 + tone, g)
        d, f = r.capture(0x8BE, 4, N); a, b = d[:, 1].astype(np.int8).astype(float), d[:, 2].astype(np.int8).astype(float)
        u = (d[:, 1].astype(int) << 8 | d[:, 2]).astype(np.int16).astype(float)
        print("tone", tone, "gain", g, "rate %.0f rssi %.1f" % (f, -d[:, 0].mean() / 2), "| 8bf %s mean %.1f sd %.1f | 8c0 %s mean %.1f sd %.1f | complex %s | 16 bit %s mean %.0f sd %.0f" % (pk(a, f), a.mean(), a.std(), pk(b, f), b.mean(), b.std(), pk(a + 1j * b, f), pk(u, f), u.mean(), u.std()), d[:5, 1:3].tolist())
