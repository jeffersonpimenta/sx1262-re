"""Does any register follow a received tone? HackRF carrier at several offsets, amplifier off. The radio only receives."""
import json, time
import numpy as np
from hackrf import HackRF
from sx import SX
F0 = 916e6; GAIN = 20; N = 16384
def spec(x):
    x = x - x.mean()
    if not np.any(x): return None
    p = np.abs(np.fft.fft(x * np.hanning(len(x)))) ** 2; return p
def views(d):
    """named real or complex series from a (n, 4) byte capture"""
    s = d.astype(np.int8).astype(float); o = {f"b{i}": s[:, i] for i in range(4)}
    w = d.astype(np.uint16)
    for n, a, b in (("be", 0, 1), ("le", 1, 0)):
        h = (w[:, a] << 8 | w[:, b]).astype(np.int16).astype(float); l = (w[:, a + 2] << 8 | w[:, b + 2]).astype(np.int16).astype(float)
        o[n + "01"], o[n + "23"], o[n + "iq"] = h, l, h + 1j * l
    o["b0b1"] = s[:, 0] + 1j * s[:, 1]; o["b2b3"] = s[:, 2] + 1j * s[:, 3]
    for i in range(4):
        for k in range(8): o[f"bit{i}.{k}"] = (d[:, i] >> k & 1).astype(float)
    return o
res = {}; t0 = time.time()
with SX() as r, HackRF() as h:
    r.init(F0); r.cmd("f", 16000000)
    for mode, setup in (("fsk467", r.fsk), ("lora500", lambda: r.lora(7, 6))):
        live = {}
        for tone in (None, 0, 20e3, 90e3, 0.5e6 if mode == "" else 150e3):
            h.stop()
            if tone is not None: h.tx(F0 + tone, GAIN)
            r.standby(); setup(); r.rx(); rs = np.mean([r.rssi() for _ in range(10)])
            act = r.activity(0, 0x1000, 60); live[str(tone)] = sorted(act)
            line = []
            for a in (0x819, 0x8BE, 0x8F0, 0x8CA):
                d, f = r.capture(a, 4, N)
                best = max(((float(p.max() / np.median(p)), n, float(np.argmax(p) / N * f)) for n, x in views(d).items() if len(np.unique(x)) > 1 for p in [spec(x)]), default=(0, "-", 0))
                line.append("%03x %.0fx %s@%.0f" % (a, *best))
            print(mode, "tone", tone, "rssi %.1f" % rs, "|", " | ".join(line), "| live", " ".join("%03x" % a for a in sorted(act)), flush=True)
        res[mode] = live
        h.stop()
json.dump(res, open("../captures/exp02.json", "w")); print("%.0f s" % (time.time() - t0))
