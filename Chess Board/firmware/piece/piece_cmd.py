"""Commands for a self-moving piece, as the bytes a reader writes into its NFC tag (same format as src/cmd.c).

    python piece_cmd.py path 7 "go 50 turn 90 go 100"     command number 7 -> NFC Type 2 WRITE frames (A2 page 4 bytes)
    python piece_cmd.py test 8                            self-test: forward, back, left, right
    python piece_cmd.py config --circ 37.70 --track 23.4  settings block
    python piece_cmd.py status 5C07020010...              decodes the 16 status bytes (pages 48h-4Bh)

The number must differ from the last one the piece did (1-255). Write the frames in the order shown.
"""
import argparse, struct, sys
STATE = ["idle", "moving", "done", "error"]; ERR = ["", "battery too low to start", "ran empty on the way", "bad command", "watchdog reset"]
def crc(b):
    c = 0xFFFF
    for x in b:
        c ^= x << 8
        for _ in range(8): c = (c << 1 ^ 0x1021 if c & 0x8000 else c << 1) & 0xFFFF
    return c
def command(seq, op, legs=(), speed=0, flags=0):
    """legs: ("go", mm) or ("turn", degrees); + is forward / left"""
    assert 1 <= seq <= 255 and len(legs) <= 12
    w = [(0x8000 if k == "turn" else 0) | (round(v * 10) & 0x7FFF) for k, v in legs]
    b = bytes([0xC5, seq, op, len(legs), speed, flags]) + struct.pack("<12H", *(w + [0] * (12 - len(w))))
    return b + struct.pack("<H", crc(b))
def config(circ=37.699, track=23.4, speed=80, accel=300, power=100, left_back=0, right_back=0, start=2150, stop=1900):
    b = struct.pack("<BBHHBBBBHH", 0xCF, 1, round(circ * 1000), round(track * 1000), speed, accel // 10, power, left_back | right_back << 1, start, stop)
    return b + struct.pack("<H", crc(b))
def status(b):
    if b[0] != 0x5C or crc(b[:14]) != struct.unpack("<H", b[14:16])[0]: return None
    seq, st, er, mv, ver, legs, lf, lb, low = struct.unpack("<BBBHBBhhH", b[1:14])
    return dict(command=seq, state=STATE[st], error=ERR[er], millivolts=mv, lowest=low, firmware=ver, legs_done=legs, line_front=lf, line_back=lb)
def frames(page, b):
    """last block first, so the first 4 bytes (which make it valid) land last"""
    p = [(page + i // 4, b[i:i + 4]) for i in range(0, len(b), 4)]
    return ["A2 %02X %s" % (n, d.hex(" ").upper()) for n, d in p[:0:-1] + p[:1]]
if __name__ == "__main__":
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); s = a.add_subparsers(dest="what", required=True)
    p = s.add_parser("path"); p.add_argument("seq", type=int); p.add_argument("text"); p.add_argument("--speed", type=int, default=0)
    p = s.add_parser("test"); p.add_argument("seq", type=int)
    p = s.add_parser("config")
    for k, d in dict(circ=37.699, track=23.4).items(): p.add_argument("--" + k, type=float, default=d)
    for k, d in dict(speed=80, accel=300, power=100, left_back=0, right_back=0, start=2150, stop=1900).items(): p.add_argument("--" + k.replace("_", "-"), type=int, default=d)
    p = s.add_parser("status"); p.add_argument("hex", nargs="+")
    o = vars(a.parse_args()); what = o.pop("what")
    if what == "status": print(status(bytes.fromhex("".join(o["hex"]))) or "not a valid status block"); sys.exit()
    if what == "path":
        t = o["text"].replace(",", " ").split(); print("\n".join(frames(0x40, command(o["seq"], 1, [(t[i], float(t[i + 1])) for i in range(0, len(t), 2)], o["speed"]))))
    elif what == "test": print("\n".join(frames(0x40, command(o["seq"], 2))))
    else: print("\n".join(frames(0x4C, config(**o))))
