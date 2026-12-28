"""What do the unexplained live registers follow? Mean and spread of each against tone level (HackRF, amplifier off) and tone offset. The radio only receives."""
import sys, json
import numpy as np
from hackrf import HackRF
from sx import SX
F0 = 916e6; mode = sys.argv[1]
REG = [0x8BE, 0x8BF, 0x8C0, 0x8C9, 0x8CA, 0x8F3] + ([0x74A, 0x76E, 0x771, 0x795, 0x796, 0x8BD] if mode == "lora" else [0x6B8, 0x8BD])
FT = 4e6; ton = lambda off: np.exp(2j * np.pi * off * np.arange(40000) / FT)
LV = [None, -40, -30, -20, -10, 0]; OF = [-200e3, -100e3, -50e3, -20e3, 0, 20e3, 50e3, 100e3, 200e3]
def sample(r): return {a: r.capture(a, 1, 1500)[0].reshape(-1).astype(np.int16) for a in REG}
with SX() as r, HackRF() as h:
    r.init(F0); r.cmd("f", 16000000)
    (r.fsk if mode == "fsk" else lambda: r.lora(7, 4))(); r.rx(); out = {}
    for kind, xs in (("level dB at +20 kHz", LV), ("offset kHz at -10 dB", OF), ("repeat of level", [None, -20, 0])):
        cols = []
        for x in xs:
            h.stop()
            if x is not None: h.tx(F0, 20, (ton(x) * 10 ** (-10 / 20) if kind.startswith("off") else ton(20e3) * 10 ** (x / 20)) * .95)
            r.standby(); r.rx(); cols.append(sample(r))
        print(kind, [x if x is None or not kind.startswith("off") else x / 1e3 for x in xs]); out[kind] = [{a: [float(c[a].mean()), float(c[a].std())] for a in REG} for c in cols]
        for a in REG: print("  %03x  " % a, "  ".join("%5.1f/%-4.1f" % (c[a].mean(), c[a].std()) for c in cols), "| values", len(set(np.concatenate([c[a] for c in cols]).tolist())), flush=True)
    h.stop(); print("status %02x" % r.status())
json.dump(out, open("../captures/exp36_%s.json" % mode, "w"))
