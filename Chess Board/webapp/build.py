"""Builds the web app into one self-contained HTML file.

    python build.py            write dist/chessboard.html
    python build.py --check    fail if dist/chessboard.html is out of date (CI)

src/index.html names its parts with <!-- @css file --> and <!-- @js file -->;
__VERSION__ becomes the contents of VERSION. Output uses LF line endings so the
result is the same on Windows and in CI.
"""
import pathlib
import re
import sys

HERE = pathlib.Path(__file__).resolve().parent
SRC = HERE / "src"
OUT = HERE / "dist" / "chessboard.html"


def read(path):
    return path.read_text(encoding="utf-8").replace("\r\n", "\n")


def build():
    version = read(HERE / "VERSION").strip()
    if not re.fullmatch(r"\d+\.\d+\.\d+", version):
        sys.exit(f"VERSION must look like 1.2.3, got {version!r}")
    html = read(SRC / "index.html")

    def inline(match):
        kind, name = match.group(1), match.group(2)
        text = read(SRC / name)
        if "</script" in text.lower() or "</style" in text.lower():
            sys.exit(f"{name} contains a closing tag that would break inlining")
        if kind == "css":
            return f"<style>\n{text}</style>"
        return f"<script>\n/* {name} */\n{text}</script>"

    html = re.sub(r"<!-- @(css|js) ([\w./-]+) -->", inline, html)
    html = html.replace("__VERSION__", version)
    return html


def main():
    html = build()
    if "--check" in sys.argv:
        current = read(OUT) if OUT.exists() else ""
        if current != html:
            sys.exit("dist/chessboard.html is out of date: run python build.py")
        print("dist is up to date")
        return
    OUT.parent.mkdir(exist_ok=True)
    OUT.write_text(html, encoding="utf-8", newline="\n")
    print(f"wrote {OUT.relative_to(HERE)} ({len(html.encode()) // 1024} KB)")


if __name__ == "__main__":
    main()
