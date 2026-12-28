"""The 64 KB space with the patch window open: twice after reset, then with Semtech's patch loaded. Read only apart from the patch."""
import time
from sx import SX
import patch
W = patch.semtech()
with SX() as r:
    def dump(n):
        patch.window(r, 1); b = r.rd(0, 0x10000); patch.window(r, 0); open(f"../dump/win_{n}.bin", "wb").write(b); return b
    r.init(); a = dump("a"); b = dump("b")
    print("differences between two dumps:", [hex(i) for i in range(65536) if a[i] != b[i]][:20])
    patch.load(r, W); time.sleep(.02)
    print("patched: status %02x errors %04x" % (r.status(), r.errors()), r.rd(0x320, 16))
    c = dump("patched"); got = [int.from_bytes(c[0x8000 + 4 * i:0x8004 + 4 * i], "big") for i in range(len(W))]
    print("patch read back equal:", got == W, sum(x == y for x, y in zip(got, W)), len(W))
    d = [i for i in range(0x1000, 65536) if b[i] != c[i]]; print("changed above 0x1000: %d, %04x-%04x" % (len(d), d[0], d[-1]) if d else "none")
