"""How fast does the output power follow 0x0883? Our code in the radio switches the power code between 6 and 12 (about -3 and +3 dBm, constants in the program) at different rates during a carrier.
The HackRF measures the amplitude swing at that rate against the slowest one, and the phase swing that comes with it. 924 MHz, 30 ms, ended by the ESP32 (firmware command K)."""
import time
import numpy as np
from hackrf import HackRF
from sx import SX
import patch
from asm816 import *
from exp109_core_fm import FS, F0, record, carrier
LOW, HIGH = 6, 12
def am(h, base, ms=20):
    """half periods of h clocks; the bits of 0x0883 above the power code stay as they are"""
    n = round(ms * 1e-3 * 16e6 / (2 * h)); assert HIGH <= 15 and base & 31 == 0
    return [ptr(0, 0x0883), imm("move", "i1l", base | HIGH), imm("move", "i1h", base | LOW), imm("move", "r0", n & 255), imm("move", "r1", n >> 8),
            "L:", st("i1l", 0), [NOP] * (h - 1), st("i1h", 0), [NOP] * (h - 4), reg("dec", "r0", "r0"), reg("decc", "r1", "r1"), j("c1", "L"), ret()]
if __name__ == "__main__":
    with SX() as r, HackRF(fs=FS) as h:
        r.cmd("N", 0); r.init(F0); r.cmd("f", 8000000); r.tx_setup(F0); r.cmd("K", "8000/D1"); v = r.rd(0x883)[0]; base = v & 0xE0; print("0x0883 after a carrier at -9 dBm: %02x" % v); ref = None
        for hc in (400, 160, 80, 40, 20, 10):
            patch.load(r, commands(None, am(hc, base)), run=False); r.tx_setup(F0); z, s = record(h, lambda: r.cmd("K", "30000/D1/9A00")); y, T = carrier(z); y = y[int(.003 * FS):int(.018 * FS)]; n = np.arange(len(y)); rate = 16e6 / 2 / hc; w = np.hanning(len(y))
            a = np.abs(y); a = a / a.mean(); ph = np.unwrap(np.angle(y)); ph -= np.polyval(np.polyfit(n, ph, 1), n)
            amp = lambda q: max(2 * np.abs(np.sum(q * w * np.exp(-2j * np.pi * (rate + d) / FS * n))) / w.sum() for d in np.arange(-60, 61, 15)); A, P = amp(a - 1), amp(ph); ref = ref or A
            print("%6.0f kHz = %4.2f M changes/s: amplitude swing %.4f, %5.1f dB to the slowest; phase swing %.4f rad; strongest to weakest %.1f dB | %s" % (rate / 1e3, 2 * rate / 1e6, A, 20 * np.log10(A / ref), P, 20 * np.log10(np.percentile(a, 98) / np.percentile(a, 2)), s), flush=True)
        print("ideal swing for a 6 dB square wave: %.4f" % (4 / np.pi * (10 ** (6 / 20) - 1) / (10 ** (6 / 20) + 1))); r.init(); print("status %02x errors %04x" % (r.status(), r.errors()))
