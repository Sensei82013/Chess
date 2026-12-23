"""Builds the web app into one self-contained HTML file.

    python build.py            write dist/chessboard.html, and a gzipped copy the
                               firmware serves (firmware/chessboard/main/web/app.html.gz)
    python build.py --check    fail if either is out of date (CI)

src/index.html names its parts with <!-- @css file --> and <!-- @js file -->;
__VERSION__ becomes the contents of VERSION. Output uses LF line endings so the
result is the same on Windows and in CI.
"""
import gzip
import pathlib
import re
import sys

HERE = pathlib.Path(__file__).resolve().parent
SRC = HERE / "src"
OUT = HERE / "dist" / "chessboard.html"
# the board serves the same app from its own web server (web.c embeds this)
FW_COPY = HERE.parent / "firmware" / "chessboard" / "main" / "web" / "app.html.gz"
# and tells an open app which version it carries, so the app can reload after a flash
FW_VERSION = FW_COPY.with_name("app_version.h")


def version_header(version):
    return ("/* Written by webapp/build.py: the web app version in app.html.gz. */\n"
            f'#define WEB_APP_VERSION "{version}"\n')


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
        # compare what's inside: gzip bytes can differ between zlib versions
        fw = gzip.decompress(FW_COPY.read_bytes()).decode("utf-8") if FW_COPY.exists() else ""
        if fw != html:
            sys.exit("the firmware's copy of the app is out of date: run python build.py")
        if (read(FW_VERSION) if FW_VERSION.exists() else "") != version_header(read(HERE / "VERSION").strip()):
            sys.exit("the firmware's app_version.h is out of date: run python build.py")
        print("dist and the firmware copy are up to date")
        return
    OUT.parent.mkdir(exist_ok=True)
    OUT.write_text(html, encoding="utf-8", newline="\n")
    data = html.encode("utf-8")
    FW_COPY.write_bytes(gzip.compress(data, compresslevel=9, mtime=0))
    FW_VERSION.write_text(version_header(read(HERE / "VERSION").strip()), encoding="utf-8", newline="\n")
    print(f"wrote {OUT.relative_to(HERE)} ({len(data) // 1024} KB) and the firmware copy "
          f"({FW_COPY.stat().st_size // 1024} KB gzipped)")


if __name__ == "__main__":
    main()
