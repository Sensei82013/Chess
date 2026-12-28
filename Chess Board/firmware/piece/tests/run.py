"""Host tests of the piece firmware's logic (src/cmd.c, src/motion.c): python tests/run.py   ($CC, gcc, clang or pip's ziglang)"""
import os, shutil, subprocess, sys, tempfile
H = os.path.dirname(os.path.abspath(__file__)); S = os.path.join(H, "..", "src")
cc = [os.environ["CC"]] if os.environ.get("CC") else next(([x] for x in ("gcc", "clang") if shutil.which(x)), [sys.executable, "-m", "ziglang", "cc"])
bad = 0
with tempfile.TemporaryDirectory() as t:
    for name in ("test_piece", "test_main"):
        exe = os.path.join(t, name + ".exe")
        subprocess.run(cc + ["-std=gnu11", "-O2", "-Wall", "-Wextra", "-Wno-unknown-pragmas", "-D_USE_MATH_DEFINES", "-o", exe, os.path.join(H, name + ".c"),
                             os.path.join(S, "cmd.c"), os.path.join(S, "motion.c"), "-lm"], check=True)
        print(name); bad += subprocess.run([exe]).returncode
# the Python helper and the firmware must agree byte for byte
sys.path.insert(0, os.path.join(H, "..")); import piece_cmd as p
with tempfile.TemporaryDirectory() as t:
    c, exe = os.path.join(t, "x.c"), os.path.join(t, "x.exe")
    open(c, "w").write("""#include <stdio.h>
#include "%s/cmd.h"
int main(void){ cmd_t c = {7, 1, 3, 60, 0, {{0, 500}, {1, -900}, {0, -1250}}}; unsigned char b[32]; cmd_pack(&c, b); for (int i = 0; i < 32; i++) printf("%%02x", b[i]);
config_pack(&CONFIG_DEFAULT, b); for (int i = 0; i < 16; i++) printf("%%02x", b[i]);
status_t s = {3, 2, 0, 2, 2510, 2333, -120, 88}; status_pack(&s, b); for (int i = 0; i < 16; i++) printf("%%02x", b[i]); }""" % S.replace("\\", "/"))
    subprocess.run(cc + ["-o", exe, c, os.path.join(S, "cmd.c")], check=True)
    x = bytes.fromhex(subprocess.run([exe], capture_output=True, text=True).stdout)
ok = x[:32] == p.command(7, 1, [("go", 50), ("turn", -90), ("go", -125)], 60) and x[32:48] == p.config() and p.status(x[48:])["line_front"] == -120
print("piece_cmd.py agrees with cmd.c" if ok else "FAIL: piece_cmd.py and cmd.c differ")
sys.exit(bad + (not ok))
