"""Small assembler for the CoolRISC 816 core of the SX1262, only the instructions whose coding was worked out from Semtech's public patch and tested on the chip.
22 bit words; immediates, direct addresses and jump targets are stored inverted. The host puts one word in four addresses of the patch RAM (patch.py)."""
R = {n: i for i, n in enumerate("i0l i0h i1l i1h i2l i2h i3l i3h ipl iph stat r3 r2 r1 r0 a".split())}   # i3 is the stack pointer
OP = dict(cmp=1, and_=2, move=10, or_=11, add=12, addc=13, inc=0x11, incc=0x15, cpl=0x18, shl=0x1A, dec=0x1B, rolc=0x1E, decc=0x1F)
RET, RETI, NOP = 0x23FFFF, 0x3F3FFF, 0x3FFFFF
JCC = dict(c0=0x30, nz=0x32, always=0x33, c1=0x34, z=0x36, call=0x3A)
OK, FAIL = 2, 8      # return value of a command handler in r3:r2
def _h(op): return (op >> 4) << 16 | (op & 15) << 12
def imm(op, r, v): return 0x0E0000 + _h(OP[op]) | R[r] << 8 | ~v & 255
def reg(op, d, s1, s2="a"):
    """two operands: d = s1 op s2; one operand: d = op s1"""
    if op == "move" or OP[op] > 15: return 0x0C0000 + _h(OP[op]) | 0xF00 | R[s1] << 4 | R[d]
    return 0x0C0000 + _h(OP[op]) | R[s1] << 8 | R[s2] << 4 | R[d]
def ld(r, i, off=0, op="move"): return (0x18 | i << 1) << 16 | _h(OP[op]) | R[r] << 8 | off    # r = op (i,off)
def st(r, i, off=0): return 0x02C000 | i << 12 | R[r] << 8 | off
def push(r): return 0x037000 | R[r] << 8 | 0xFF
def pop(r): return 0x16A001 | R[r] << 8
def ptr(i, a): return [imm("move", "i%dh" % i, a >> 8), imm("move", "i%dl" % i, a & 255)]
def j(cond, label): return (cond, label)
def assemble(src, base=0x8000):
    """src: words, lists of words, "label:" and j() to a label or an address; returns the words"""
    flat = []
    def walk(q):
        for t in q: walk(t) if isinstance(t, list) else flat.append(t)
    walk(src); lab, pc = {}, base
    for t in flat:
        if isinstance(t, str): lab[t.rstrip(":")] = pc
        else: pc += 1
    return [JCC[t[0]] << 16 | ~(t[1] if isinstance(t[1], int) else lab[t[1]]) & 0xFFFF if isinstance(t, tuple) else t for t in flat if not isinstance(t, str)]
def commands(d9=None, c9a=None, c9b=None, c9c=None, vectors=(None,) * 5):
    """A complete patch. The ROM command table (index: opcode & 0x1f) sends 0x19 to 0x1c to 0x8006, 0x800c, 0x8012, 0x8018.
    Each argument is the body of a handler that ends with ret(). 0x8000 to 0x8003 return 0 and 0x8004 returns from an interrupt, as in Semtech's patch;
    vectors: other bodies for these five."""
    names = ["d9", "c9a", "c9b", "c9c"]; src = [j("always", "v%d" % k if vectors[k] else "zero") for k in range(4)] + [j("always", "v4") if vectors[4] else RETI, RETI]
    for n in names: src += [j("always", n)] + [NOP] * 5
    src += ["zero:", ret(0)]
    for n, b in zip(names, (d9, c9a, c9b, c9c)): src += [n + ":", b if b is not None else ret(OK)]
    for k, b in enumerate(vectors):
        if b: src += ["v%d:" % k, b]
    return assemble(src)
def ret(v=OK): return [imm("move", "r2", v), imm("move", "r3", 0), RET]
if __name__ == "__main__":       # the coding against words of Semtech's patch
    import patch
    W = set(patch.semtech())
    T = dict(ld=ld("r3", 0), ldsp=ld("i1l", 3, 1), par=ld("r1", 2, 4), dec=reg("dec", "r1", "r1"), shl=reg("shl", "r2", "r2"), rolc=reg("rolc", "r3", "r3"), inc=reg("inc", "r2", "r2"), incc=reg("incc", "r3", "r3"),
             move=reg("move", "i0l", "r2"), addc=imm("addc", "i0h", 4), st=st("a", 0, 0xE), push=push("ipl"), pop=pop("iph"), imm=imm("move", "a", ord("6")), ret=RET, reti=RETI, nop=NOP, cpl=reg("cpl", "r3", "r2"),
             andi=imm("and_", "r3", 0xFE), cmpm=ld("r3", 2, 3, "cmp"), decm=ld("r3", 2, 4, "dec"))
    print({k: ("ok" if v in W else "NOT IN PATCH %06x" % v) for k, v in T.items()})
