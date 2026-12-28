"""Static view of the ROM dump (dump/win_a.bin, made on your own chip with exp05; not in this repository).
Only the low 16 of 22 bits of each instruction are visible: rom address = 0x4000 + 2 * pc. The upper 6 bits are guessed."""
import collections, re, sys
D = open("../dump/win_a.bin", "rb").read()
ROM = [int.from_bytes(D[0x4000 + 2 * i:0x4002 + 2 * i], "big") for i in range(0x2000)]
REG = "I0L I0H I1L I1H I2L I2H I3L I3H IPL IPH STAT R3 R2 R1 R0 A".split()
ALU = "CMPA CMP AND SUBS SUBD SUBDC MULA SUBSC XOR ? MOVE OR ADD ADDC MUL TSTB".split()
def pointers(code=ROM, base=0):
    """(pc, index register, address) where both halves are loaded as immediates within 3 instructions"""
    o = []
    for i, w in enumerate(code):
        for lo in (0, 2, 4):
            for a, b in ((lo, lo + 1), (lo + 1, lo)):
                if w >> 8 == 0xA0 | a:
                    for j in (1, 2):
                        if i + j < len(code) and code[i + j] >> 8 == 0xA0 | b:
                            v = {a: ~w & 255, b: ~code[i + j] & 255}; o.append((base + i, lo // 2, v[lo + 1] << 8 | v[lo])); break
    return o
def text(w):
    """most plausible readings of one low half"""
    t, r, n = w >> 12, REG[w >> 8 & 15], w & 255; c = ~w & 0xFFFF; o = []
    if w == 0xFFFF: return "NOP/RET/PUSH/POP"
    if c < 0x2000: o.append("J/CALL %04x" % c)
    if t == 10: o.append("%s=#%02x | [%02x] | (i+%02x)" % (r, ~n & 255, ~n & 255, n))
    elif t == 11 : o.append("[%02x]=%s | %s|=.." % (~n & 255, r, r))
    elif t >= 12: o.append("(I%d+%02x)=%s | %s %s,#%02x" % (t & 3, n, r, ALU[t], r, ~n & 255))
    elif 4 <= t < 8: o.append("push (I%d)=%s | %s %s" % (t & 3, r, ALU[t], r))
    else: o.append("%s %s,#%02x" % (ALU[t], r, ~n & 255))
    return " | ".join(o)
def listing(a, b):
    for i in range(a, b): print("%04x  %04x  %s" % (i, ROM[i], text(ROM[i])))
if __name__ == "__main__":
    if len(sys.argv) == 3: listing(int(sys.argv[1], 16), int(sys.argv[2], 16))
    else:
        c = collections.defaultdict(list)
        for pc, k, a in pointers(): c[a].append(pc)
        for a in sorted(c): print("%04x x%d  %s" % (a, len(c[a]), " ".join("%04x" % p for p in c[a][:12])))
