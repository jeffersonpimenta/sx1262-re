"""Shared by exp89 and exp90. Receiving a LoRa packet that jumps many times: the recorded packet (exp47) is moved by the HackRF over 8 channels of 200 kHz, first jump 4 ms after the start of the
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
