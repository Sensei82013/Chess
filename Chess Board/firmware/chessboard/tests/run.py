"""Builds and runs the host tests of components/core.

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


def main():
    sources = glob.glob(os.path.join(CORE, "*.c")) + [os.path.join(HERE, "test_core.c")]
    with tempfile.TemporaryDirectory() as tmp:
        exe = os.path.join(tmp, "test_core.exe" if os.name == "nt" else "test_core")
        cmd = compiler() + ["-std=gnu11", "-O2", "-Wall", "-Wextra", "-Werror",
                            "-Wno-missing-field-initializers",
                            "-I", os.path.join(CORE, "include"), "-o", exe] + sources + ["-lm"]
        subprocess.run(cmd, check=True)
        sys.exit(subprocess.run([exe]).returncode)


if __name__ == "__main__":
    main()
