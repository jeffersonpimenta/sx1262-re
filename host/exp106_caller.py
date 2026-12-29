"""Who calls a command handler? The handler stores the return address (ip), the stack pointer and all registers; the host then reads the stack (it ends at 0x0320)."""
import time
from sx import SX
import patch, rom
from asm816 import *
M = 0x0340; N = ["ipl", "iph", "i3l", "i3h", "stat", "i0l", "i0h", "i1l", "i1h", "i2l", "i2h", "r3", "r2", "r1", "r0"]
def snap():    # i0 is used as the pointer, so its entry is not valid
    return [ptr(0, M), [st(n, 0, k) for k, n in enumerate(N)], ptr(0, 0x02C0), ptr(1, 0x0360), imm("move", "r0", 0x60), "C:", ld("a", 0), st("a", 1), reg("inc", "i0l", "i0l"), reg("inc", "i1l", "i1l"), reg("dec", "r0", "r0"), j("nz", "C"), ret()]
with SX() as r:
    r.init(); patch.load(r, commands(None, snap()), run=False); r.x(0x9A, 0x11, 0x22); time.sleep(.005)
    v = dict(zip(N, r.rd(M, len(N)))); print({k: "%02x" % x for k, x in v.items()}); s = r.rd(0x360, 0x60); sp = v["i3h"] << 8 | v["i3l"]; print("sp %04x, stack:" % sp, s[sp - 0x2C0:].hex(" "))
    ip = v["iph"] << 8 | v["ipl"]; print("return address %04x" % ip)
    c = [ip] + [s[k + 1] << 8 | s[k] for k in range(sp - 0x2C0, 0x5F)] + [s[k] << 8 | s[k + 1] for k in range(sp - 0x2C0, 0x5F)]
    print("possible return addresses", ["%04x" % a for a in c if 0 < a < 0x2000])
    for a in dict.fromkeys(a for a in c if 0x20 < a < 0x2000): print("--- %04x" % a); rom.listing(max(0, a - 14), min(0x2000, a + 14))
