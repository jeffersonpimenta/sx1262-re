"""Use the SX1262 as a small software radio.
  python iq.py rx FILE.cf32 --freq 916e6 --rate 500e3 --seconds 2 [--gain auto|min|max]    record I/Q (one bit per component, complex float32)
  python iq.py adc FILE.cf32 --freq 916e6 [--gain max]                                     8 ms from the raw converter bits: linear, 1 MSa/s, +/-240 kHz
  python iq.py lin FILE.cf32 --freq 916e6 --seconds 10 [--gain max] [--shift 4]             continuous, linear, 250 kSa/s, usable to about +/-80 kHz
  python iq.py scan FILE.csv --freq 915e6 --span 26e6 [--sweeps 20]                         spectrum by retuning in receive, about 8 ms per 131 points; frequency, median, maximum dBm
  python iq.py tx FILE.cf32 --freq 920e6 [--rate 125e3]                                    send complex float32 samples, at most 0.2 s
Sending is limited to 915.2-927.8 MHz and +6 dBm here, and to 915.4-927.2 MHz, +6 dBm and 0.2 s in the firmware. The file must stay within +/-60 kHz.
rx rates: 1e6, 800e3, 500e3, 400e3, 250e3, 125e3, 62.5e3 (the receiver bandwidth is about half of the rate)."""
import argparse
import numpy as np
from sx import SX
BW = {1e6: 0x09, 800e3: 0x11, 500e3: 0x0A, 400e3: 0x12, 250e3: 0x0B, 125e3: 0x0C, 62.5e3: 0x0D}; GAIN = {"auto": 7, "min": 0, "max": 4}; STEPS = 125e3; SCAN_CLOCKS = (16000000, 11428571)   # 80 MHz / 5 and / 7: common multiples only every 80 MHz
LV = np.interp(np.arange(16), [0, 2, 4, 6, 8, 10, 12, 14, 15], [-14.2, -11.9, -9.5, -8.1, -5.9, -4.3, -2.6, -.9, 0.])    # measured dB per power code (exp32)
def receive(r, f, rate, n, gain="auto"):
    code = BW[rate]; r.standby(); r.fsk(bw=code); r.freq(f); r.rx(); r.wr(0x89F, GAIN[gain])
    try: z, st = r.stream(int(n), SX.STEP[code])
    finally: r.wr(0x89F, 7)
    return z, st
def receive_adc(r, f, gain="max", dec=32):
    """about 8 ms at 32 MSa/s / dec from the sigma-delta bits; linear, unlike receive(); boosted gain. One real branch: the mirror band 500 kHz below f folds in"""
    r.standby(); r.fsk(bw=0x09); r.freq(f); r.x(8, 0, 0, 0, 0, 0, 0, 0, 0); r.rx(); r.wr(0x8AC, 0x97); r.wr(0x89F, GAIN[gain])
    try: x = r.adc(mode=1)
    finally: r.wr(0x89F, 7); r.wr(0x8AC, 0x94)
    n = np.arange(len(x)); h = np.sinc((np.arange(1025) - 512) * 2 * 240e3 / 32e6) * np.blackman(1025); h /= h.sum(); L = 1 << 19
    return 2 * np.fft.ifft(np.fft.fft(x * np.exp(-2j * np.pi * 250e3 / 32e6 * n), L) * np.fft.fft(h, L))[1024:len(x)][::dec]
def receive_linear(r, f, n, gain="max", shift=4, bits=8):
    """n continuous linear samples at 250 kSa/s; raise shift for weak signals, lower it when the samples reach +/-1"""
    r.standby(); r.fsk(bw=0x09); r.freq(f); r.x(8, 0, 0, 0, 0, 0, 0, 0, 0); r.rx(); r.wr(0x8AC, 0x97); r.wr(0x89F, GAIN[gain])
    try: return r.linear(int(n), shift, bits)
    finally: r.wr(0x89F, 7); r.wr(0x8AC, 0x94)
def scan(r, f, span, sweeps=20, step=200e3):
    """frequencies, power in dBm (sweeps, n). Two SPI clocks take turns and the lower reading counts, because the SPI traffic makes lines at multiples of its clock"""
    n = int(span / step) + 1; g = f - span / 2 + step * np.arange(n); r.standby(); r.fsk(bw=0x09); r.freq(f); r.rx(); o = []
    for _ in range(sweeps):
        q = []
        for hz in SCAN_CLOCKS: r.cmd("f", hz); q.append(r.scan(g[0], step, n, 10, 3)[0])
        o.append(np.min(q, 0))
    r.cmd("f", 8000000); return g, np.array(o)
def polar(w, early=1):
    """complex samples at 125 kHz to frequency offsets (Hz) and power codes; the amplitude goes one step early (exp33)"""
    ph = np.unwrap(np.angle(w)); want = np.diff(ph, append=ph[-1]).cumsum() / 2 / np.pi * STEPS; q = 32e6 / 2**25; o = np.empty(len(w)); got = 0.
    for i in range(len(w)): o[i] = np.round(np.clip(want[i] - got, -80e3, 80e3) / q) * q; got += o[i]
    a = np.abs(w); a = np.r_[a[early:], np.zeros(early)]; return o, np.abs(20 * np.log10(np.maximum(a / a.max(), 1e-3))[:, None] - LV).argmin(1)
def load(r, f, w):
    """prepare a burst; r.polar_fire(STEPS) then sends it"""
    if len(w) > .2 * STEPS: raise ValueError("longer than 0.2 s")
    o, c = polar(w); r.tx_setup(f); r.freq(f); r.polar_load(f + o, c)
if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); p.add_argument("what", choices=["rx", "adc", "lin", "scan", "tx"]); p.add_argument("file"); p.add_argument("--freq", type=float, required=True)
    p.add_argument("--rate", type=float); p.add_argument("--span", type=float, default=26e6); p.add_argument("--sweeps", type=int, default=20); p.add_argument("--shift", type=int, default=4); p.add_argument("--seconds", type=float, default=1); p.add_argument("--gain", choices=GAIN, default="auto"); a = p.parse_args()
    with SX() as r:
        r.init(a.freq); r.cmd("f", 8000000)
        if a.what == "rx":
            if (a.rate or 500e3) not in BW: p.error("rate must be one of %s" % ", ".join("%g" % k for k in BW))
            z, st = receive(r, a.freq, a.rate or 500e3, (a.rate or 500e3) * a.seconds, a.gain); z.astype(np.complex64).tofile(a.file); print("%d samples written | %s" % (len(z), st))
        elif a.what == "scan":
            g, o = scan(r, a.freq, a.span, a.sweeps); np.savetxt(a.file, np.c_[g, np.median(o, 0), o.max(0)], "%.0f,%.1f,%.1f", header="Hz,median dBm,maximum dBm", comments=""); k = int(np.median(o, 0).argmax()); print("%d points, %d sweeps; strongest %.1f MHz, %.1f dBm" % (len(g), len(o), g[k] / 1e6, np.median(o, 0)[k]))
        elif a.what == "lin":
            z, st = receive_linear(r, a.freq, 250e3 * a.seconds, a.gain if a.gain != "auto" else "max", a.shift); z.astype(np.complex64).tofile(a.file); print("%d samples at 250 kSa/s written, peak %.2f | %s" % (len(z), np.abs(z.view(float)).max(), st))
        elif a.what == "adc": z = receive_adc(r, a.freq, a.gain if a.gain != "auto" else "max"); z.astype(np.complex64).tofile(a.file); print("%d samples at 1 MSa/s written" % len(z))
        else:
            w = np.fromfile(a.file, np.complex64); t = a.rate or STEPS; n = int(len(w) * STEPS / t)
            if t != STEPS: x = np.arange(n) * t / STEPS; w = np.interp(x, np.arange(len(w)), w.real) + 1j * np.interp(x, np.arange(len(w)), w.imag)
            load(r, a.freq, w); print(r.polar_fire(STEPS))
