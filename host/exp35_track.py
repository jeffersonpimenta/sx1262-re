"""Offline, on the captures of exp33: is the error in long bursts a slow phase walk? Known symbols are used for timing, frequency and the first 32 symbols only;
after that the phase follows the receiver's own decisions. Control: the same receiver given an unrelated random symbol list must fail (a shifted copy of the list is no control: timing search undoes it)."""
import sys
import numpy as np
import exp33_qam_tx as q
q.ALPH["64QAM"] = np.array([x + 1j * y for x in range(-7, 8, 2) for y in range(-7, 8, 2)]) / np.sqrt(42)
got = np.load(sys.argv[3] if len(sys.argv) > 3 else "../captures/exp33.npy", allow_pickle=True)
def track(z, sym, A, sps1, mu=.15):
    h = q.rrc(sps1); m = min(len(sym), 200); w = np.zeros(m * sps1, complex); w[::sps1] = sym[:m]; w = np.convolve(w, h); x = z[1000:]; t = np.arange(len(x)) * 1e-6; R = np.conj(np.fft.fft(w, 1 << 16)); best = (0,)
    for f in np.arange(2900, 4300, 10): c = np.abs(np.fft.ifft(np.fft.fft((x * np.exp(-2j * np.pi * f * t))[:len(w) + 2500], 1 << 16) * R)[:2500]); best = max(best, (c.max(), f, int(c.argmax())))
    _, f, k = best; y = np.convolve((x * np.exp(-2j * np.pi * f * t))[k:], h)[len(h) - 1:][::sps1][:len(sym)]; g = np.vdot(sym[:32], y[:32]) / np.vdot(sym[:32], sym[:32]); y = y / g; p = 0.; v = 0.; out = np.empty(len(y), complex); d = np.empty(len(y), int)
    for n in range(len(y)):
        u = y[n] * np.exp(-1j * p); d[n] = np.abs(u - A).argmin(); r = sym[n] if n < 32 else A[d[n]]; e = np.angle(u * np.conj(r)); v += mu * mu / 4 * e; p += mu * e + v; out[n] = u
    return out, d
part, parts = (int(sys.argv[1]), int(sys.argv[2])) if len(sys.argv) > 2 else (0, 1)   # split over processes
for name, baud, dl, i, z, st in got[part::parts]:
    A = q.ALPH[name]; s1 = int(1e6 / baud); o, d = track(z, A[i], A, s1); n = len(d); bad = d[32:] != i[32:n]; s = A[i[:n]]; u = np.random.default_rng(99).integers(0, len(A), len(i)); c = track(z, A[u], A, s1)[1]; cb = (c[32:] != u[32:len(c)]).mean()
    print("%-5s %5.2f kBd delay %s: EVM %4.1f %%, wrong %3d of %d, by quarter %s | control wrong %.0f %% (chance %.0f)" % (name, baud / 1e3, dl, 100 * np.sqrt((np.abs(o[32:] - s[32:]) ** 2).mean()), bad.sum(), len(bad), [int(b.sum()) for b in np.array_split(bad, 4)], 100 * cb, 100 - 100 / len(A)), flush=True)
