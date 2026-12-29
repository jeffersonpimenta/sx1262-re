"""How fast is the core, and how fast can it sample a register into RAM (0x0400 to 0x04ff)?"""
import time
import numpy as np
from sx import SX
import patch
from asm816 import *
M, B = 0x0340, 0x0400
def loop(name, extra=()):
    """parameter 0 * 65536 turns of dec and jump (+ extra); BUSY stays high until the end"""
    return [push("i2h"), ptr(1, 0x9A), ld("i2h", 1, 0), imm("move", "r1", 0), imm("move", "r0", 0),
            name + ":", list(extra), reg("dec", "r0", "r0"), j("nz", name), reg("dec", "r1", "r1"), j("nz", name), reg("dec", "i2h", "i2h"), j("nz", name),
            pop("i2h"), ret()]
def sampler(src):
    """256 samples of a register, 4 instructions each"""
    return [ptr(1, src), ptr(0, B), "S:", ld("a", 1), st("a", 0), reg("inc", "i0l", "i0l"), j("nz", "S"), ret()]
def unrolled(src): return [ptr(1, src), ptr(0, B), [[ld("a", 1), st("a", 0, n)] for n in range(256)], ret()]
def run(r, op, *p):
    """seconds until BUSY is low again"""
    t = time.perf_counter(); r.x(op, *p)
    while "busy=1" in r.cmd("p"):
        if time.perf_counter() - t > 5: raise RuntimeError("the handler does not end")
    return time.perf_counter() - t
with SX() as r:
    for mode in ("standby RC", "standby XOSC", "FSK receive", "LoRa receive"):
        r.init(); patch.load(r, commands(None, loop("L"), loop("K", [NOP] * 4), sampler(0x08BE)), run=False)
        if mode == "standby XOSC": r.x(0x80, 1)
        if mode[0] == "F": r.fsk(); r.freq(916e6); r.rx()
        if mode[0] == "L": r.lora(); r.freq(916e6); r.rx()
        d = []
        for op in (0x9A, 0x9B):
            d.append(np.median([run(r, op, 9) - run(r, op, 1) for _ in range(5)]) / 8 / 65536)
        nop = (d[1] - d[0]) / 4
        print("%-13s turn %.1f ns, with 4 NOP %.1f ns -> one instruction %.2f ns = %.2f MHz; status %02x errors %04x" % (mode, d[0] * 1e9, d[1] * 1e9, nop * 1e9, 1e-6 / nop, r.status(), r.errors()))
        r.x(0x9C, 0); time.sleep(.01); x = np.frombuffer(r.rd(B, 256), np.uint8); print("   256 samples of 0x08be, %d changes, first" % np.count_nonzero(np.diff(x.astype(int))), x[:40].tolist())
