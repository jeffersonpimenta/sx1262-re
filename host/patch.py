"""Patch RAM of the SX1262: volatile, lost at reset. The Semtech patch is read from a RadioLib header, not kept in this repository."""
import os, re
REF = os.environ.get("SX_PATCH_H", "../dump/SX126x_patch_scan.h")
def semtech():
    t = open(REF).read(); t = t[t.index("patch_scan[] RADIO"):]
    return [int(x, 16) for x in re.findall(r"0x([0-9a-fA-F]{6})\b", t)]
def window(r, on): r.wr(0x0610, 0x10 if on else 0x00)
def load(r, words, base=0x8000, run=True):
    """write 32 bit words, four addresses per word, then PRAM update"""
    r.standby(); window(r, True)
    for i, w in enumerate(words): r.wr(base + 4 * i, *w.to_bytes(4, "big"))
    window(r, False)
    if run: r.x(0xD9)
