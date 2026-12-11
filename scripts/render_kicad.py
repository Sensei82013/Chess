import argparse
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
from zipfile import ZipFile

from PIL import Image, ImageOps

from clean_schematics import AESTHETIC, make_copies


ROOT = Path(__file__).resolve().parents[1]
PRODUCT = ROOT / "Chess Board" / "PCBs" / "product"
TILES = ("A5-D8", "E5-H8", "A1-D4", "E1-H4")
MARGIN = 48
PHOTO_BACKGROUND = "#101722"
GERBER_BACKGROUND = "#101722"
GERBER_STYLES = {
    "front-silkscreen": (
        ("F_Silkscreen.gto", "#eae8df"),
        ("Edge_Cuts.gm1", "#64788c"),
    ),
    "copper": (
        ("F_Cu.gtl", "#44c9df"),
        ("B_Cu.gbl", "#d68b53"),
        ("Edge_Cuts.gm1", "#64788c"),
    ),
    "back-silkscreen": (
        ("B_Silkscreen.gbo", "#fff3da"),
        ("F_Cu.gtl", "#3bc2d9"),
        ("B_Cu.gbl", "#b87848"),
        ("Edge_Cuts.gm1", "#64788c"),
    ),
}
X2_ATTRIBUTES = re.compile(rb"^%T[AFOD][^%]*\*%\r?$", re.MULTILINE)


def run(*command):
    subprocess.run(command, check=True)


def pcb_render(board, scratch, side, *options):
    output = scratch / "3d.png"
    dims = ("--width", "1900", "--height", "1900")
    run(
        "kicad-cli", "pcb", "render", *dims, "--side", side,
        "--background", "transparent", "--output", output, *options, board,
    )
    with Image.open(output) as image:
        return image.crop(image.getchannel("A").getbbox())


def gerber_layers(archive, scratch, tile):
    layers = {}
    with ZipFile(archive) as bundle:
        for layer in sorted({layer for style in GERBER_STYLES.values() for layer, _ in style}):
            name = f"Tile-{tile}-{layer}"
            layers[layer] = scratch / name
            # Gerbv 2.8 cannot read KiCad's X2 metadata; it is not part of the image geometry.
            layers[layer].write_bytes(X2_ATTRIBUTES.sub(b"", bundle.read(name)))
    return layers


def gerber_render(layers, style, scratch, *, detail=False):
    output = scratch / "gerber.png"
    colors = [f"--foreground={color}" for _, color in style]
    dimensions = ("--dpi=400", "--window_inch=8.82x8.82") if detail else ("--window=1450x1450",)
    run(
        "gerbv", "--export=png", "--antialias", "--border=0",
        f"--background={GERBER_BACKGROUND}", *dimensions,
        *colors, "--output", output, *(layers[layer] for layer, _ in style),
    )
    with Image.open(output) as image:
        return image.convert("RGB")


def save(image, out, name, *, indexed=False):
    framed = Image.new("RGB", (image.width + 2 * MARGIN, image.height + 2 * MARGIN), PHOTO_BACKGROUND)
    framed.paste(image, (MARGIN, MARGIN), image.getchannel("A") if image.mode == "RGBA" else None)
    if indexed:
        framed = framed.quantize(colors=256, dither=Image.Dither.NONE)
    framed.save(out / f"{name}.png", optimize=True)


def square(image, size):
    return image.resize((size, size), Image.Resampling.LANCZOS)


def assemble(images, size, underside=False):
    order = (1, 0, 3, 2) if underside else (0, 1, 2, 3)
    first = images[0]
    canvas = Image.new(first.mode, (2 * size, 2 * size))
    for slot, index in enumerate(order):
        canvas.paste(square(images[index], size), (slot % 2 * size, slot // 2 * size))
    return canvas


def crop(image, bounds):
    return image.crop(tuple(round(v * size) for v, size in zip(bounds, image.size * 2)))


def schematics(project, scratch, out, tile):
    pdf = scratch / "schematic.pdf"
    run("kicad-cli", "sch", "export", "pdf", "--pages", "1,2,18", "--output", pdf, project)
    reader = {"A1-D4": "a4", "A5-D8": "a8", "E1-H4": "e4", "E5-H8": "e8"}[tile]
    sheets = ("root", f"reader-{reader}", "leds")
    for page, name in enumerate(sheets, 1):
        destination = out / f"tile-{tile.lower()}-schematic-{name}-clean"
        run("pdftoppm", "-f", str(page), "-l", str(page), "-singlefile",
            "-scale-to", "3300", "-png", pdf, destination)


def render_schematics(out, scratch):
    make_copies()
    for tile in TILES:
        name = f"Tile {tile}"
        schematics(AESTHETIC / name / f"{name}.kicad_sch", scratch, out, tile)


def render(out, scratch):
    top, bottom = [], []
    gerbers = {name: [] for name in GERBER_STYLES}
    for tile in TILES:
        print(f"Rendering tile {tile}", flush=True)
        name = f"tile-{tile.lower()}"
        project = PRODUCT / f"Tile {tile}" / f"Tile {tile}"
        board = project.with_suffix(".kicad_pcb")
        for side, photos in (("top", top), ("bottom", bottom)):
            image = pcb_render(board, scratch, side)
            photos.append(image)
            save(image, out, f"{name}-{side}")

        layers = gerber_layers(project.parent / "fab" / f"Tile-{tile}-gerbers.zip", scratch, tile)
        for style, settings in GERBER_STYLES.items():
            image = gerber_render(layers, settings, scratch)
            if style == "back-silkscreen":
                image = ImageOps.mirror(image)
            gerbers[style].append(image)
        if tile == "A1-D4":
            angled = pcb_render(board, scratch, "top", "--rotate", "325,0,32", "--zoom", "0.68")
            save(angled, out, f"{name}-angled")
            detail = ImageOps.mirror(gerber_render(layers, GERBER_STYLES["back-silkscreen"], scratch, detail=True))
            save(crop(detail, (0.75, 0.00, 1.00, 0.25)), out, "detail-usb-c-and-rank-04")
            save(crop(detail, (0.62, 0.29, 1.00, 0.52)), out, "detail-esp32-and-a3-coil")
            save(crop(top[-1], (0.04, 0.46, 0.66, 0.97)), out, "detail-front-rims-and-slits")

    save(assemble(top, 1450), out, "board-top", indexed=True)
    save(assemble(bottom, 1450, underside=True), out, "board-bottom", indexed=True)
    for style, images in gerbers.items():
        whole = assemble(images, 1450, underside=style == "back-silkscreen")
        save(whole, out, f"board-gerber-{style}")


def main():
    parser = argparse.ArgumentParser(description="Render the four production Chess Board tiles.")
    parser.add_argument("--output-dir", type=Path, default=ROOT / "docs" / "renders")
    parser.add_argument("--schematics", action="store_true", help="render only the presentation schematics")
    args = parser.parse_args()
    for tool in ("kicad-cli", "pdftoppm" if args.schematics else "gerbv"):
        if shutil.which(tool) is None:
            parser.error(f"{tool} is required")
    args.output_dir.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="chess-render-") as workdir:
        (render_schematics if args.schematics else render)(args.output_dir, Path(workdir))


if __name__ == "__main__":
    main()
