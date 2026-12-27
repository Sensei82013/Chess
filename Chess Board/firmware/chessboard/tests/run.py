"""Builds and runs the host tests: components/core, and the reader driver
(main/st25r100.c, calibrate.c) against simulated chips.

Uses $CC, else gcc/clang on the PATH, else the Zig compiler from the
`ziglang` Python package (pip install ziglang).
"""
import glob
import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
CORE = os.path.join(HERE, "..", "components", "core")
MAIN = os.path.join(HERE, "..", "main")


def compiler():
    if os.environ.get("CC"):
        return [os.environ["CC"]]
    for name in ("gcc", "clang"):
        if shutil.which(name):
            return [name]
    try:
        import ziglang  # noqa: F401
    except ImportError:
        sys.exit("no C compiler: install gcc or clang, or run: pip install ziglang")
    return [sys.executable, "-m", "ziglang", "cc"]


def run(tmp, name, sources, include=()):
    exe = os.path.join(tmp, name + (".exe" if os.name == "nt" else ""))
    cmd = compiler() + ["-std=gnu11", "-O2", "-Wall", "-Wextra", "-Werror",
                        "-Wno-missing-field-initializers"]
    for path in (os.path.join(CORE, "include"), *include):
        cmd += ["-I", path]
    subprocess.run(cmd + ["-o", exe] + sources + ["-lm"], check=True)
    return subprocess.run([exe]).returncode


def main():
    core = glob.glob(os.path.join(CORE, "*.c"))
    driver = [os.path.join(MAIN, f) for f in ("st25r100.c", "calibrate.c")]
    with tempfile.TemporaryDirectory() as tmp:
        failed = run(tmp, "test_core", core + [os.path.join(HERE, "test_core.c")])
        failed |= run(tmp, "test_reader", core + driver + [os.path.join(HERE, "test_reader.c")],
                      [MAIN, os.path.join(HERE, "stubs")])
    sys.exit(failed)


if __name__ == "__main__":
    main()
