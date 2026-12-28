"""Shared by exp56 and exp57: flags, a receiver that has just taken a packet, waiting for a packet, flipping a bit and back."""
import time
from exp50_fsk_rearm import setup
def irq(r): return int.from_bytes(r.x(0x12, read=3)[2:], "big")
def fresh(r):
    """a new receive that has taken its first packet"""
    setup(r); r.rx(); t = time.time()
    while time.time() - t < .2 and not irq(r) & 2: pass
    r.x(2, 3, 0xFF)
def comes(r, wait):
    r.x(2, 3, 0xFF); t = time.time()
    while time.time() - t < wait:
        if irq(r) & 2: return True
    return False
def flip(r, a, k): v = r.rd(a)[0]; r.wr(a, v ^ 1 << k); ok = r.rd(a)[0] != v; r.wr(a, v); return ok
