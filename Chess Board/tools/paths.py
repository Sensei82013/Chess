"""Where everything lives in the Chess Board folder (reorganised 2026-11-22).

    Chess Board/
      PCBs/
        lib/                    ChessBoard library (+ inbox/ for vendor downloads)
        product/                the official product: Tile <name>/, Link Post/, _staging/
        test boards/            NFC Test 2x2/, piece boards/<part>/
        concepts/               Board Overview/ (assembled preview, never fab), ESP32 fit/
      CAD/                      every non-PCB 3D model, laid out like the Fusion project
        Pieces/                 the official pieces (saber): <Piece>/ = standard height,
                                <Piece>/Short/, <Piece>/Tall/; set assembly, discs, previews
        Board/                  the base (carved-wood PLA quadrants + assemblies)
        Concepts/               parked piece styles, the hub/link sketch, the old 9-piece base
        Test Parts/             fit and function test prints
        _sync/                  Fusion sync request/state/log (folders starting "_" never go to Fusion)
      _build/                   preview meshes and render scratch (not CAD, rebuilt by the scripts)
      datasheets/, fonts/, tools/

Every script takes its folders from here, so a future move is one edit.
KiCad projects sit two folders below PCBs/ (product/<x>, test boards/<x>,
concepts/<x>), so "${KIPRJMOD}/../../lib" reaches the library; the piece boards
are one level deeper and use "../../../lib" (lib_rel() works it out).
"""
import os

TOOLS = os.path.dirname(os.path.abspath(__file__))
CHESS = os.path.dirname(TOOLS)                       # "Chess Board"
PCBS = os.path.join(CHESS, "PCBs")
LIB = os.path.join(PCBS, "lib")
PRETTY = os.path.join(LIB, "ChessBoard.pretty")
SYMLIB = os.path.join(LIB, "ChessBoard.kicad_sym")
SHAPES = os.path.join(LIB, "ChessBoard.3dshapes")
INBOX = os.path.join(LIB, "inbox")                   # vendor symbols/footprints/STEP downloads

PRODUCT = os.path.join(PCBS, "product")
TILES = PRODUCT                                      # "Tile <name>/" folders
STAGING = os.path.join(PRODUCT, "_staging")
POST = os.path.join(PRODUCT, "Link Post")

TEST = os.path.join(PCBS, "test boards")
NFC_TEST = os.path.join(TEST, "NFC Test 2x2")
PIECE_BOARDS = os.path.join(TEST, "piece boards")

CONCEPTS = os.path.join(PCBS, "concepts")
OVERVIEW = os.path.join(CONCEPTS, "Board Overview")
ESP32_FIT = os.path.join(CONCEPTS, "ESP32 fit")

# ---- CAD (reorganised 2026-11-22 to match the Fusion project "Chess Board")
CAD = os.path.join(CHESS, "CAD")
CAD_PIECES = os.path.join(CAD, "Pieces")
CAD_BOARD = os.path.join(CAD, "Board")
CAD_CONCEPTS = os.path.join(CAD, "Concepts")
CAD_TEST = os.path.join(CAD, "Test Parts")
HUB_CONCEPT = os.path.join(CAD_CONCEPTS, "Hub link")
SYNC_DIR = os.path.join(CAD, "_sync")
SYNC_REQUEST = os.path.join(SYNC_DIR, "fusion-sync-request.txt")
# Build cache outside CAD/ (user, 2026-11-22: CAD/ holds STEP files only; Bambu Studio
# makes its own meshes): coarse preview meshes for the renders and render scratch.
BUILD = os.path.join(CHESS, "_build")
BOARD_PREVIEW = os.path.join(BUILD, "board")
HUB_PREVIEW = os.path.join(BUILD, "hub")
RENDER_TMP = os.path.join(BUILD, "render_tmp")
PRODUCT_STYLE = "saber"                              # the piece style in CAD/Pieces


def style_dir(style):
    """Folder of a piece style: the product style in CAD/Pieces, the rest under Concepts."""
    if style == PRODUCT_STYLE:
        return CAD_PIECES
    return os.path.join(CAD_CONCEPTS, "Pieces - " + style)


def piece_dir(style, cfg, piece):
    """Where a piece's STEP/STL files go. Product: Pieces/<Piece>/ (standard height),
    Pieces/<Piece>/Short|Tall/. Concept styles: <style dir>/Short|Standard|Tall/."""
    if style == PRODUCT_STYLE:
        d = os.path.join(CAD_PIECES, piece.capitalize())
        return d if cfg == "standard" else os.path.join(d, cfg.capitalize())
    return os.path.join(style_dir(style), cfg.capitalize())


def preview_dir(style, cfg):
    """Coarse preview meshes for the renders (in _build/, outside CAD/)."""
    return os.path.join(BUILD, "pieces", style, cfg)


def tile_dir(name, tiles=TILES):
    return os.path.join(tiles, f"Tile {name}")


def lib_rel(proj_dir, target=LIB):
    """'${KIPRJMOD}/../..' style path from a project folder to the library (or a file in it)."""
    return "${KIPRJMOD}/" + os.path.relpath(target, proj_dir).replace(os.sep, "/")
