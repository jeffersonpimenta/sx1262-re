"""Receiving a LoRa packet that jumps many times: the recorded packet (exp47) is moved by the HackRF over 8 channels of 200 kHz, first jump 4 ms after the start of the
payload, then every T. The firmware follows (command H). The time shift between both is found first; then T = 8, 4, 2 and 1.024 ms (every symbol). Control: receiver
follows a different order of channels."""
import time
import numpy as np
from hackrf import HackRF
from sx import SX, frf
from exp28_tx import F0
from exp47_replay import listen, FILE, MSG
y = np.load(FILE); n = len(y); OFF = 2e5 * (np.array([3, 6, 0, 5, 2, 7, 1, 4]) - 3); P0 = 13.5e-3; D = 4e-3
def wave(T, N):
    t = np.arange(n) / 4e6; k = np.where(t < P0 + D, 0, np.minimum(np.floor((t - P0 - D) / T).astype(int) + 1, N)); return np.r_[y * np.exp(2j * np.pi * np.cumsum(OFF[k % 8]) / 4e6), np.zeros(80000)]
def run(r, T, N, shift, order, sec):
    listen(r); r.upload(b"".join(frf(F0 + o) for o in OFF[order])); g = k = 0; t0 = time.time()
    while time.time() - t0 < sec:
        r.x(2, 3, 0xFF); q = r.cmd("H", 8, round((D + shift) * 1e6), round(T * 1e6), N)
        if "irq" not in q: continue
        f = int(q.split("irq=")[1][:4], 16)
        if f & 2: k += 1; b = r.x(0x13, read=3); g += not f & 0x40 and r.x(0x1E, b[3], read=1 + len(MSG))[-len(MSG):] == MSG
    return g, k
with SX() as r, HackRF() as h:
    r.init(F0); r.cmd("f", 8000000); same = np.arange(8); other = np.array([0, 2, 1, 4, 3, 6, 5, 7]); h.tx(F0, 26, wave(4e-3, 8)); best = []
    for s in np.arange(-1.6e-3, 1.7e-3, .4e-3): g, k = run(r, 4e-3, 8, s, same, 1.1); best.append((g / max(k, 1), s)); print("T 4 ms, shift %+.1f ms: %d of %d" % (s * 1e3, g, k), flush=True)
    top = max(b[0] for b in best); s0 = float(np.mean([s for a, s in best if a > .9 * top])); print("shift used: %+.2f ms" % (s0 * 1e3))
    for T, N in ((8e-3, 4), (4e-3, 8), (2.048e-3, 16), (1.024e-3, 32)):
        h.stop(); h.tx(F0, 26, wave(T, N)); a = run(r, T, N, s0, same, 4); b = run(r, T, N, s0, other, 1.5); print("jump every %.3f ms, %2d jumps: %d of %d right | wrong order of channels: %d of %d" % (T * 1e3, N, *a, *b), flush=True)
    h.stop()
