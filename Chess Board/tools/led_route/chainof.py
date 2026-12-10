import sys, json, re, pcbnew
b = pcbnew.LoadBoard(sys.argv[1])
din, dout = {}, {}
for fp in b.GetFootprints():
    r = fp.GetReference()
    if not re.fullmatch(r"D\d{3,4}", r): continue
    for p in fp.Pads():
        if p.GetNumber() == "1": din[r] = p.GetNetname()
        if p.GetNumber() == "3": dout[r] = p.GetNetname()
routed = {}
for t in b.GetTracks():
    routed[t.GetNetname()] = routed.get(t.GetNetname(), 0) + 1
bydin = {v: k for k, v in din.items()}
cur = bydin["LED_DIN"]; order = [cur]
while dout.get(cur) in bydin:
    cur = bydin[dout[cur]]; order.append(cur)
SQ = {n: "abcd"[(n - 1) % 4] + str(4 - (n - 1) // 4) for n in range(1, 17)}
KN = {1: "NW", 2: "NE", 3: "SE", 4: "SW"}
out = []
for i, r in enumerate(order):
    n, k = int(r[1:-2]), int(r[-2:])
    nin = din[r]
    out.append(f"{i+1:2d} {r:6s} {SQ[n]}{KN[k]}  in {nin.replace('/LEDs/',''):8s} {'ok' if routed.get(nin) else '--'}")
print("\n".join(out)); print("last DOUT", dout[order[-1]], len(order))
