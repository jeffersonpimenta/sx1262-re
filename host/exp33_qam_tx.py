"""PSK and QAM transmitted by the SX1262 with polar register writes (frequency and power), received by the HackRF. At most +6 dBm.
Measured level per power code (exp32) is used as the amplitude table; the delay between both paths is found by measurement."""
import sys
import numpy as np
from hackrf import HackRF
from sx import SX
from exp28_tx import F0, FS, record, active
F1 = 920.2e6; RATE = 125e3
CODE = np.array([0, 2, 4, 6, 8, 10, 12, 14, 15]); LEVEL = np.array([-14.2, -11.9, -9.5, -8.1, -5.9, -4.3, -2.6, -.9, 0.]); LV = np.interp(np.arange(16), CODE, LEVEL)
def rrc(sps, span=8, a=.35):
    t = np.arange(-span * sps, span * sps + 1) / sps; x = np.where(np.abs(t) < 1e-9, 1e-9, t); x = np.where(np.abs(np.abs(4 * a * x) - 1) < 1e-9, x + 1e-7, x); h = (np.sin(np.pi * x * (1 - a)) + 4 * a * x * np.cos(np.pi * x * (1 + a))) / (np.pi * x * (1 - (4 * a * x) ** 2)); return h / np.sqrt((h ** 2).sum())
ALPH = {"QPSK": np.exp(1j * np.pi / 4 * np.array([1, 3, 5, 7])), "8PSK": np.exp(1j * np.pi / 4 * np.arange(8)), "16QAM": np.array([x + 1j * y for x in (-3, -1, 1, 3) for y in (-3, -1, 1, 3)]) / np.sqrt(10)}
def shape(sym, sps): x = np.zeros(len(sym) * sps, complex); x[::sps] = sym; return np.convolve(x, rrc(sps))
def polar(w, d):
    """frequency and code sequences; d: steps by which the amplitude is sent later than the frequency"""
    ph = np.unwrap(np.angle(w)); f = np.diff(ph, append=ph[-1]) / 2 / np.pi * RATE; f = np.clip(f, -80e3, 80e3); e = 0; o = np.empty(len(f)); q = 32e6 / 2**25
    want = np.cumsum(np.diff(ph, append=ph[-1])) / 2 / np.pi * RATE; got = 0
    for i in range(len(f)): v = np.clip(want[i] - got, -90e3, 90e3); v = np.round(v / q) * q; o[i] = v; got += v     # frequency error is carried on, so the phase does not drift
    a = np.abs(w); a = np.interp(np.arange(len(a)) - d, np.arange(len(a)), a); dB = 20 * np.log10(np.maximum(a / a.max(), 1e-3)); return o, np.abs(dB[:, None] - LV).argmin(1)
def receive(z, sym, sps1):
    """EVM and decisions; one complex gain and frequency for the whole burst, no equaliser"""
    h = rrc(sps1); w = np.zeros(len(sym) * sps1, complex); w[::sps1] = sym; w = np.convolve(w, h); x = z[1000:1000 + len(w) + 2500]; t = np.arange(len(x)) * 1e-6
    def corr(n, grid): R = np.conj(np.fft.fft(w[:n], 1 << 15)); return max((c.max(), f, int(c.argmax())) for f in grid for c in [np.abs(np.fft.ifft(np.fft.fft((x * np.exp(-2j * np.pi * f * t))[:n + 2500], 1 << 15) * R)[:2500])])
    n = min(len(w), 6000); _, f, k = corr(n, np.arange(2.5e3, 6e3, 60)); _, f, k = corr(n, np.arange(f - 80, f + 80, 10))
    y = np.convolve((x * np.exp(-2j * np.pi * f * t))[k:], h)[len(h) - 1:][::sps1][:len(sym)]; n = np.arange(len(y)); s = sym[:len(y)]
    for _ in range(4): p = np.unwrap(np.angle(np.convolve(y * np.conj(s), np.ones(15), "same"))); y = y * np.exp(-1j * np.polyval(np.polyfit(n, p, 1), n))
    g = np.vdot(s, y) / np.vdot(s, s); y = y / g; return y, s, np.sqrt((np.abs(y - s) ** 2).mean()), f
def analyse(got):
    for name, baud, d, i, z, st in got:
        if z is None: print(name, baud, "not seen", st); continue
        A = ALPH[name]; y, s, e, f = receive(z, A[i], int(1e6 / baud)); w = int((np.abs(y[:, None] - A).argmin(1) != i[:len(y)]).sum()); print("%-5s %5.2f kBd delay %s: EVM %5.1f %%, symbols wrong %4d of %d, offset %.0f Hz | %s" % (name, baud / 1e3, d, 100 * e, w, len(y), f, st.split(" status")[0]), flush=True)
if __name__ == "__main__":
    rng = np.random.default_rng(5); jobs = [("16QAM", 12.5e3, d, 250) for d in (-2, -1, 0, 1, 2)] + [(m, b, None, n) for b, n in ((12.5e3, 800), (25e3, 1500), (31.25e3, 2000)) for m in ("QPSK", "8PSK", "16QAM")]; got = []
    D = float(sys.argv[1]) if len(sys.argv) > 1 else -1.
    with SX() as r, HackRF(fs=FS) as h:
        r.init(F0); r.cmd("f", 16000000)
        for name, baud, d, nsym in jobs:
            A = ALPH[name]; i = rng.integers(0, len(A), nsym); o, c = polar(shape(A[i], int(RATE / baud)), D if d is None else d); r.tx_setup(F0); r.freq(F1); r.polar_load(F1 + o, c); z, st = record(h, lambda: r.polar_fire(RATE), vga=20)
            a = active(z); got.append((name, baud, d, i, None if a is None else (z * np.exp(-2j * np.pi * (F1 - F0) / 1e6 * np.arange(len(z))))[a[0] - 1500:a[1] + 1500].astype(np.complex64), st))
    np.save("../captures/exp33.npy", np.array(got, object), allow_pickle=True); print("captured", flush=True)
    analyse(got)
