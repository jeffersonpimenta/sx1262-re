"""Does an instruction with another destination also write the accumulator a? Each case starts with a = 0x11 and stores a afterwards."""
import time
from sx import SX
import patch
from asm816 import *
M = 0x0340
C = dict(nothing=[], move_imm=[imm("move", "r3", 0x22)], load=[ld("r3", 1, 0)], move_reg=[reg("move", "r3", "r2")], add_imm=[imm("add", "r3", 1)], inc=[reg("inc", "r3", "r3")], cmp_imm=[imm("cmp", "r3", 1)], push_pop=[push("r3"), pop("r3")])
with SX() as r:
    r.init(); r.wr(M + 0x10, 0x33)
    b = [[ptr(0, M), ptr(1, M + 0x10), imm("move", "r2", 0x44), imm("move", "r3", 0x55), imm("move", "a", 0x11), c, st("a", 0, k)] for k, c in enumerate(C.values())]
    patch.load(r, commands(None, [b, ret()]), run=False); r.x(0x9A, 0); time.sleep(.005); print({k: "%02x" % v for k, v in zip(C, r.rd(M, len(C)))}, "(a was 11)")
