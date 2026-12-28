"""Read-only map: the 64 KB register space in standby and in receive, then which bytes move. No transmission."""
import json, os, time
from sx import SX
os.makedirs("../dump", exist_ok=True); os.makedirs("../captures", exist_ok=True)
t0 = time.time()
def runs(b, skip):
    o = []; i = 0
    while i < len(b):
        if b[i] in skip: i += 1; continue
        j = i
        while j < len(b) and any(x not in skip for x in b[j:j + 16]): j += 1
        o.append((i, j)); i = j
    return o
with SX() as r:
    r.cmd("R"); print("after reset: status %02x errors %04x" % (r.status(), r.errors()), "version", r.rd(0x320, 16))
    d = {}
    def dump(name):
        b = bytearray()
        for a in range(0, 0x10000, 256):
            b += r.rd(a, 256)
            if a % 0x1000 == 0 and r.status() in (0, 0xFF): raise RuntimeError(f"radio lost at {a:#x}")
        d[name] = bytes(b); open(f"../dump/{name}.bin", "wb").write(b); print(name, "%.1f s" % (time.time() - t0), "status %02x" % r.status())
    dump("reset")
    r.init(); print("init: status %02x errors %04x" % (r.status(), r.errors())); dump("standby")
    r.fsk(); r.rx(); print("rx: status %02x rssi %.1f" % (r.status(), r.rssi())); dump("rx_fsk")
    r.standby(); r.lora(); r.rx(); dump("rx_lora")
    print("non-constant areas in standby:", [f"{a:04x}-{b - 1:04x}" for a, b in runs(d["standby"], (0, 0xFF))][:60])
    live = {}
    r.standby(); r.fsk(); r.rx()
    for a in range(0, 0x1000, 64): live.update(r.activity(a, 64, 100))
    print("live bytes in FSK receive, 0000-0fff:")
    for a, v in live.items(): print("  %04x changes %3d and %02x or %02x" % (a, *v))
    json.dump({hex(a): v for a, v in live.items()}, open("../captures/exp01_live.json", "w"))
