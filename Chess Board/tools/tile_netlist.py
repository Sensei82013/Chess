"""The four reader tiles' circuit: squares, MCU pin map and schematic UUIDs. Plain Python.

Shared by make_reader_tiles.py (board) and make_tile_sch.py (schematic), so
references, nets and the footprint <-> symbol links match on both sides.

Each tile = the test board's circuit (nfc_netlist.py) with 16 readers instead
of 4: one STM32G070 drives the tile's 16 ST25R100s.

MCU pin map (chosen 2026-11-21 for the tiles; the test board keeps its own):
  * IRQ of reader n -> PB(n-1). PB0..PB15 are 16 different pin numbers, so
    every IRQ gets its own EXTI line.
  * BSS (chip select) of reader n -> PC0..PC12, PD0..PD2.
  * SPI1 PA5/6/7, reader reset PA8, USART2 PA2/3, LED PA4, SWD PA13/14 as on
    the test board.
Reader n is 1..16, row-major from the tile's north-west square.
"""
import os, sys, uuid
import kicad_symlib
import nfc_netlist as NL

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import paths
SYMLIB = paths.SYMLIB


def nc_net(sym, ref, num):
    """KiCad's name for the net of a no-connect pin: unconnected-(U1-PA0-Pad17)."""
    pins = kicad_symlib.load(sym, SYMLIB)[1]
    if num not in pins:                        # footprint-only pad (mounting peg ...): no net
        return None
    name = pins[num][3].replace("/", "{slash}")
    if name in ("", "~", num):                 # KiCad leaves out a pin name that is empty or just the number
        return f"unconnected-({ref}-Pad{num})"
    return f"unconnected-({ref}-{name}-Pad{num})"

SQ, M, OFF = 50.0, 24.0, 20.0     # make_boards.py: square, border, page offset
TILE = 4 * SQ + M                 # 224
TILES = [("A5-D8", 0, 0), ("E5-H8", 1, 0), ("A1-D4", 0, 1), ("E1-H4", 1, 1)]
FILES = "ABCDEFGH"

IRQ_PINS = [f"PB{i}" for i in range(16)]
BSS_PINS = [f"PC{i}" for i in range(13)] + ["PD0", "PD1", "PD2"]
# STM32G070RBTx (LQFP64) symbol pin numbers
PIN_NO = {**{f"PB{i}": n for i, n in enumerate(
              ["27", "28", "29", "57", "58", "59", "60", "61", "62", "63", "30", "31", "32", "33", "34", "35"])},
          **{f"PC{i}": n for i, n in enumerate(
              ["13", "14", "15", "16", "25", "26", "38", "39", "48", "49", "64", "1", "2"])},
          "PD0": "50", "PD1": "51", "PD2": "52"}


def tile_squares(c, r):
    """[(n, square, local cx, cy)] for tile (c, r), n = 1..16 row-major from NW.
    cx, cy: coil centre on the tile's KiCad page (mm)."""
    out = []
    for j in range(4):
        for i in range(4):
            f = c * 4 + i
            rank = 8 - (r * 4 + j)
            gx, gy = M + f * SQ + SQ / 2, M + (8 - rank) * SQ + SQ / 2
            out.append((1 + i + 4 * j, f"{FILES[f]}{rank}", gx - c * TILE + OFF, gy - r * TILE + OFF))
    return out


def root_parts_v1(c, r):
    """SUPERSEDED (2026-11-22): the STM32-per-tile root circuit, kept because
    make_reader_tiles.py (which placed it) refers to it. See root_parts()."""
    parts = []
    for p in NL.ROOT:
        p = dict(p, pins=dict(p["pins"]))
        if p["ref"] == "U1":
            p["pins"] = {k: v for k, v in p["pins"].items() if not v.startswith(("BSS_", "IRQ_"))}
            for n, sq, _, _ in tile_squares(c, r):
                p["pins"][PIN_NO[IRQ_PINS[n - 1]]] = f"IRQ_{sq}"
                p["pins"][PIN_NO[BSS_PINS[n - 1]]] = f"BSS_{sq}"
        parts.append(p)
    return parts


# ---------------------------------------------------------------- root circuit, option B (2026-11-22)
# One ESP32-S3 on the master tile drives all 64 readers. The SPI bus reaches
# every tile through 8 pads at the tile's inner corner, pressed by pogo pins on
# the centre post (post/Link Post). On each tile:
#   pads J3 -> 33R series -> 74LVC125 buffer U5 -> tile SCLK/MOSI/RD_CS_N
#   MCP23S17 expander U3 (hardware address = tile index, HAEN on) drives
#   74HC154 decoder U4: GPA0-3 = reader address, GPA4 = TILE_EN_N (decoder
#   enable E1 + U5's MISO driver), so only one reader per tile can be selected
#   and only the enabled tile drives LINK_MISO.
#   Reader select (2026-11-22): the decoder's second enable E2 is RD_CS_N, driven
#   by the ESP32 (LINK_RDCS) like a normal SPI chip select. The expander only
#   holds the address, and no reader is selected while the expander is written,
#   so expander bytes never clock into a reader. Reader reset (RD_RESET, active
#   high) comes from U3 GPB0 with a 100k pull-down (readers run at power-up).
#   L1: cjiang FXL0420-3R3-M (moulded metal powder, not brittle like ferrite; since 2026-12-06,
#   was the Bourns SRP4020TA-3R3M, which JLC doesn't stock: same size and pads),
#   unpowered, the target the post's magnet pulls on. Pad 1 GND, pad 2 open, so
#   the winding is never a shorted turn. It sits in the middle of the link pads.
#   L2-L5 (user, 2026-12-05: "add some more inductors ... Not connected to anything, just for
#   magnetic adhesion"): the same part, both pads open (no net, so no loop either), on the bottom
#   at the junctions between files a/b and c/d (e/f and g/h) and ranks 4/3 and 2/1 (8/7 and 6/5),
#   0.75 mm off each junction away from the reader bus taps (MAG_TARGETS).
# Master tile only: ESP32-S3-WROOM-1 U10 + its LDO U11, USB-C (power + USB
# data) J2 = Hroparts TYPE-C-31-M-12 (LCSC C165948, shell legs through-hole so JLC can place it),
# MAX98357A amp U12 + speaker LS1, a BOOT recovery pad JP1 (no buttons).
MASTER = "A1-D4"
# expander address A2:A0 (pins 17, 16, 15). 2026-12-01: the turned tiles moved from 2 and 3 to 6 and 7,
# because with U3 moved north (A1-D4's layout copied to every tile) pins 16 and 17 share one strap and
# pin 15 has its own, which allows 0, 1, 6 and 7 without new routing.
TILE_INDEX = {"A1-D4": 0, "E1-H4": 1, "A5-D8": 6, "E5-H8": 7}
# pad -> net (J3, Conn_02x04). Two rows of 4 either side of L1: odd pins one row,
# even pins the other. Inner pads (3-6, nearest L1): power, ground and the reader
# select; outer pads (1, 2, 7, 8): the SPI lines, SCLK and MISO each beside a GND.
LINK_PADS = {"1": "LINK_SCLK", "2": "LINK_MISO", "3": "GND", "4": "GND",
             "5": "+5V", "6": "LINK_RDCS", "7": "LINK_MOSI", "8": "LINK_CS"}
_C, _R = NL.C, NL.R
_C6 = NL.C0603


def _part(ref, sym, fp, val, pins, at, lcsc=""):
    return dict(ref=ref, sym=sym, fp=fp, val=val, pins=pins, at=at, uv=None, lcsc=lcsc)


# Decoder pin swap per tile (2026-11-22, for the SPI bus routing on A1-D4): U4 pin -> square.
# The 74HC154 outputs are interchangeable, so they are assigned in the order the chip
# selects leave U4 (west row west then south on B.Cu, east row through vias), which
# keeps the bus planar. Firmware reads this table: decoder code = output Yk, where
# pins 1..11 = Y0..Y10 and pins 13..17 = Y11..Y15. Tiles not listed use S(n-1) = reader n.
# The other tiles carry A1-D4's routing copied by tools/spi_route/copy_route.py (E1-H4 =
# A1-D4 shifted 24 mm west, E5-H8 = A1-D4 turned 180 deg, A5-D8 = E1-H4 turned 180 deg),
# so their tables are A1-D4's with the squares mapped the same way.
DEC_REMAP = {
    "A1-D4": {"1": "D2", "2": "B4", "3": "D3", "4": "D4", "5": "A1", "6": "B3", "7": "A2", "8": "A3",
              "9": "A4", "10": "B1", "11": "B2", "13": "C1", "14": "C2", "15": "C3", "16": "C4", "17": "D1"},
    "E1-H4": {"1": "H2", "2": "F4", "3": "H3", "4": "H4", "5": "E1", "6": "F3", "7": "E2", "8": "E3",
              "9": "E4", "10": "F1", "11": "F2", "13": "G1", "14": "G2", "15": "G3", "16": "G4", "17": "H1"},
    "E5-H8": {"1": "E7", "2": "G5", "3": "E6", "4": "E5", "5": "H8", "6": "G6", "7": "H7", "8": "H6",
              "9": "H5", "10": "G8", "11": "G7", "13": "F8", "14": "F7", "15": "F6", "16": "F5", "17": "E8"},
    "A5-D8": {"1": "A7", "2": "C5", "3": "A6", "4": "A5", "5": "D8", "6": "C6", "7": "D7", "8": "D6",
              "9": "D5", "10": "C8", "11": "C7", "13": "B8", "14": "B7", "15": "B6", "16": "B5", "17": "A8"},
}


# Extra magnet targets L2-L5 (page mm, bottom side, rotation 0 = pads east-west): the junctions one square
# in from each corner of the tile's 4x4 grid, moved 0.75 mm away from the reader bus taps that sit
# 2.3-3.6 mm south of the junction (north on the turned tiles). Order: NW, NE, SW, SE as seen from the top.
MAG_TARGETS = {
    "A1-D4": [(94, 69.25), (194, 69.25), (94, 169.25), (194, 169.25)],
    "E1-H4": [(70, 69.25), (170, 69.25), (70, 169.25), (170, 169.25)],
    "E5-H8": [(70, 94.75), (170, 94.75), (70, 194.75), (170, 194.75)],
    "A5-D8": [(94, 94.75), (194, 94.75), (94, 194.75), (194, 194.75)],
}


def root_parts(c, r):
    tile = next(n for n, cc, rr in TILES if (cc, rr) == (c, r))
    idx = TILE_INDEX[tile]
    squares = tile_squares(c, r)
    P = _part
    dec = {"23": "DEC_A0", "22": "DEC_A1", "21": "DEC_A2", "20": "DEC_A3",
           "18": "TILE_EN_N", "19": "RD_CS_N", "24": "+3V3", "12": "GND"}
    for (n, sq, _, _), pin in zip(squares, ["1", "2", "3", "4", "5", "6", "7", "8", "9", "10", "11",
                                            "13", "14", "15", "16", "17"]):
        dec[pin] = f"BSS_{sq}"                                  # S(n-1) -> reader n
    if tile in DEC_REMAP:                                       # routing pin swap (see DEC_REMAP)
        dec.update({pin: f"BSS_{sq}" for pin, sq in DEC_REMAP[tile].items()})
    parts = [
        # link pads + magnet target
        P("J3", "Connector_Generic:Conn_02x04_Odd_Even", "TileLink_Pads_2x4_P2.54mm", "LINK PADS", dict(LINK_PADS), (40, 60)),
        P("L1", "Device:L", "L_cjiang_FXL0420", "FXL0420-3R3-M (magnet target)", {"1": "GND"}, (40, 105), "C167207"),
        *[P(ref, "Device:L", "L_cjiang_FXL0420", "FXL0420-3R3-M (magnet target)", {}, (20.32, 116.84 + 10.16 * k), "C167207")
          for k, ref in enumerate(("L2", "L3", "L4", "L5"))],      # extra magnet targets, no net
        # series resistors at the pads, pull-ups/downs for an unplugged tile
        P("R6", "Device:R", _R, "33R", {"1": "LINK_SCLK", "2": "SCLK_IN"}, (70, 140)),
        P("R7", "Device:R", _R, "33R", {"1": "LINK_MOSI", "2": "MOSI_IN"}, (80.16, 140)),
        P("R8", "Device:R", _R, "33R", {"1": "MISO_OUT", "2": "LINK_MISO"}, (90.32, 140)),
        P("R9", "Device:R", _R, "33R", {"1": "LINK_CS", "2": "EXP_CS"}, (100.48, 140)),
        P("R10", "Device:R", _R, "33R", {"1": "LINK_RDCS", "2": "RDCS_IN"}, (110.64, 140)),
        P("R11", "Device:R", _R, "100k", {"1": "SCLK_IN", "2": "GND"}, (70, 165)),
        P("R12", "Device:R", _R, "100k", {"1": "MOSI_IN", "2": "GND"}, (80.16, 165)),
        P("R13", "Device:R", _R, "100k", {"1": "RDCS_IN", "2": "+3V3"}, (90.32, 165)),   # unplugged: no reader selected
        P("R15", "Device:R", _R, "100k", {"1": "RD_RESET", "2": "GND"}, (130.8, 165)),   # readers run until U3 drives reset
        P("R14", "Device:R", _R, "100k", {"1": "EXP_CS", "2": "+3V3"}, (100.48, 165)),
        P("R4", "Device:R", _R, "10k", {"1": "TILE_EN_N", "2": "+3V3"}, (110.64, 165)),
        P("R5", "Device:R", _R, "10k", {"1": "EXP_RST", "2": "+3V3"}, (120.8, 165)),
        # bus buffer: 3 inputs always on, MISO driver enabled by TILE_EN_N
        P("U5", "ChessBoard:74LVC125_1U", "TSSOP-14_4.4x5mm_P0.65mm", "74LVC125APW",
          {"1": "GND", "2": "SCLK_IN", "3": "SCLK", "4": "GND", "5": "MOSI_IN", "6": "MOSI",
           "10": "GND", "9": "RDCS_IN", "8": "RD_CS_N", "13": "TILE_EN_N", "12": "MISO", "11": "MISO_OUT",
           "7": "GND", "14": "+3V3"}, (100, 75), "C6059"),
        # expander: address pins = tile index; GPA0-4 + GPB0 (reader reset) used, the rest open
        P("U3", "Interface_Expansion:MCP23S17_SS", "SSOP-28_5.3x10.2mm_P0.65mm", "MCP23S17T-E/SS",
          {"11": "EXP_CS", "12": "SCLK", "13": "MOSI", "14": "MISO", "18": "EXP_RST", "1": "RD_RESET",
           "15": "+3V3" if idx & 1 else "GND", "16": "+3V3" if idx & 2 else "GND", "17": "+3V3" if idx & 4 else "GND",
           "21": "DEC_A0", "22": "DEC_A1", "23": "DEC_A2", "24": "DEC_A3", "25": "TILE_EN_N",
           "9": "+3V3", "10": "GND"}, (175, 80), "C128577"),
        P("U4", "74xx:74LS154", "TSSOP-24_4.4x7.8mm_P0.65mm", "74HC154PW", dec, (255, 80), "C21061"),
        # ESD (2026-11-22): TVS at the link pads (the pad side of the 33R resistors), the pads
        # are what people touch while assembling. ST ESDA6V1-5SC6 on the 5 signals, SMF5.0A on +5V.
        P("U6", "Power_Protection:ESDA6V1-5SC6", "SOT-23-6", "ESDA6V1-5SC6",
          {"1": "LINK_SCLK", "3": "LINK_MOSI", "4": "LINK_MISO", "5": "LINK_CS", "6": "LINK_RDCS", "2": "GND"},
          (60, 190), "C6650"),
        P("D2", "Device:D_Zener", "D_SOD-123F", "SMF5.0A (TVS)", {"1": "+5V", "2": "GND"}, (90, 190), "C151296"),
        P("C9", "Device:C", _C, "100n", {"1": "+3V3", "2": "GND"}, (140, 140)),
        P("C10", "Device:C", _C, "100n", {"1": "+3V3", "2": "GND"}, (150.16, 140)),
        P("C11", "Device:C", _C, "100n", {"1": "+3V3", "2": "GND"}, (160.32, 140)),
        # 5 V -> 3.3 V for the tile's readers (kept from the first tile layout)
        P("U2", "Regulator_Linear:AP7361C-33E", "SOT-223-3_TabPin2", "AP7361C-33E",
          {"1": "+5V", "2": "GND", "3": "+3V3"}, (60, 215)),
        P("C5", "Device:C", _C6, "10u", {"1": "+5V", "2": "GND"}, (40, 245)),
        P("C6", "Device:C", _C6, "1u", {"1": "+5V", "2": "GND"}, (50.16, 245)),
        P("C7", "Device:C", _C6, "4.7u", {"1": "+3V3", "2": "GND"}, (75.4, 245)),
        P("C8", "Device:C", _C6, "10u", {"1": "+3V3", "2": "GND"}, (85.56, 245)),
    ]
    if tile in LED_TILES:
        parts += led_root_parts()
        next(p for p in parts if p["ref"] == "U3")["pins"]["2"] = "LED_EN"     # GPB1
        g5 = LED_GATE_5V.get(tile, "+5V")                                      # U7's 5 V: its junction's LED 5 V
        next(p for p in parts if p["ref"] == "U7")["pins"]["5"] = g5
        next(p for p in parts if p["ref"] == "C12")["pins"]["1"] = g5
    if tile != MASTER:
        return parts
    parts += [
        # Hroparts TYPE-C-31-M-12, LCSC C165948 (JLC Extended): shell legs in plated slots + 2 pegs
        # (user, 2026-12-15: "add the through holes to the usbC such that we can have it be auto
        # populated by jlcpcb"). 2026-11-22..12-15 it was the all-SMD GCT USB4216-03-A, which is not
        # on LCSC and was hand-soldered.
        P("J2", "Connector:USB_C_Receptacle_USB2.0_16P", "USB_C_Receptacle_HRO_TYPE-C-31-M-12", "TYPE-C-31-M-12",
          {"A4": "+5V", "A9": "+5V", "B4": "+5V", "B9": "+5V", "A1": "GND", "A12": "GND", "B1": "GND",
           "B12": "GND", "S1": "GND", "A5": "CC1", "B5": "CC2", "A6": "USB_DP", "B6": "USB_DP",
           "A7": "USB_DN", "B7": "USB_DN"}, (40, 320), "C165948"),
        P("R1", "Device:R", _R, "5k1", {"1": "CC1", "2": "GND"}, (75, 300)),
        P("R2", "Device:R", _R, "5k1", {"1": "CC2", "2": "GND"}, (85.16, 300)),
        # USB ESD: ST USBLC6-2SC6 on D+/D- (flow-through pins 1-6, 3-4) and VBUS
        P("U13", "Power_Protection:USBLC6-2SC6", "SOT-23-6", "USBLC6-2SC6",
          {"1": "USB_DP", "6": "USB_DP", "3": "USB_DN", "4": "USB_DN", "5": "+5V", "2": "GND"},
          (95, 345), "C7519"),
        P("U11", "Regulator_Linear:AP7361C-33E", "SOT-223-3_TabPin2", "AP7361C-33E",
          {"1": "+5V", "2": "GND", "3": "+3V3_ESP"}, (130, 215)),
        P("C23", "Device:C", _C6, "1u", {"1": "+5V", "2": "GND"}, (115, 245)),
        P("C24", "Device:C", _C6, "10u", {"1": "+3V3_ESP", "2": "GND"}, (140, 245)),
        P("C20", "Device:C", _C6, "10u", {"1": "+3V3_ESP", "2": "GND"}, (150.16, 245)),
        P("C21", "Device:C", _C, "100n", {"1": "+3V3_ESP", "2": "GND"}, (160.32, 245)),
        P("U10", "RF_Module:ESP32-S3-WROOM-1", "ESP32-S3-WROOM-1", "ESP32-S3-WROOM-1-N16R8",
          {"2": "+3V3_ESP", "1": "GND", "40": "GND", "41": "GND", "3": "ESP_EN", "27": "ESP_BOOT",
           "20": "ESP_SCLK", "19": "ESP_MOSI", "21": "LINK_MISO", "18": "ESP_CS", "17": "ESP_RDCS",
           "4": "I2S_BCLK", "5": "I2S_LRCLK", "6": "I2S_DIN", "7": "AMP_SD",
           "13": "USB_DN", "14": "USB_DP"}, (150, 330), "C2913202"),
        P("R20", "Device:R", _R, "10k", {"1": "ESP_EN", "2": "+3V3_ESP"}, (190, 300)),
        P("C22", "Device:C", _C, "1u", {"1": "ESP_EN", "2": "GND"}, (200.16, 300)),
        P("R21", "Device:R", _R, "10k", {"1": "ESP_BOOT", "2": "+3V3_ESP"}, (210.32, 300)),
        # No buttons (user, 2026-11-22): flashed over USB, which resets into download mode by
        # itself; reset = power cycle. JP1: bare pads, bridge with tweezers at power-up only
        # to force download mode if a bad firmware ever stops the USB port.
        P("JP1", "Jumper:SolderJumper_2_Open", "SolderJumper-2_P1.3mm_Open_RoundedPad1.0x1.5mm", "BOOT (recovery)",
          {"1": "ESP_BOOT", "2": "GND"}, (195, 330)),
        P("R30", "Device:R", _R, "33R", {"1": "ESP_SCLK", "2": "LINK_SCLK"}, (190, 365)),
        P("R31", "Device:R", _R, "220R", {"1": "ESP_MOSI", "2": "LINK_MOSI"}, (200.16, 365)),   # 220R, not 33R: LINK_MOSI's pad is beside +5V; limits a live-lift bridge to ~6 mA (2026-12-19)
        P("R32", "Device:R", _R, "33R", {"1": "ESP_CS", "2": "LINK_CS"}, (210.32, 365)),
        P("R33", "Device:R", _R, "33R", {"1": "ESP_RDCS", "2": "LINK_RDCS"}, (220.48, 365)),
        P("U12", "Audio:MAX98357A", "TQFN-16-1EP_3x3mm_P0.5mm_EP1.23x1.23mm", "MAX98357AETE+T",
          {"1": "I2S_DIN", "16": "I2S_BCLK", "14": "I2S_LRCLK", "4": "AMP_SDM", "7": "+5V", "8": "+5V",
           "3": "GND", "11": "GND", "15": "GND", "17": "GND", "9": "SPK_P", "10": "SPK_N"}, (265, 330), "C910544"),
        P("R24", "Device:R", _R, "100k", {"1": "AMP_SD", "2": "AMP_SDM"}, (235, 300)),
        P("C26", "Device:C", _C6, "10u", {"1": "+5V", "2": "GND"}, (245.16, 300)),
        P("C27", "Device:C", _C, "100n", {"1": "+5V", "2": "GND"}, (255.32, 300)),
        P("LS1", "Device:Speaker", "Speaker_KELIKING_KLJ-01304T_13x13mm", "KLJ-01304T-08R07W", {"1": "SPK_P", "2": "SPK_N"},
          (300, 330), "C18186315"),
    ]
    return parts


# ---------------------------------------------------------------- LEDs (2026-11-28)
# Four side-view addressable RGB LEDs per square (OPSCO SK6812SIDE-A), one at each diagonal
# corner of the coil octagon, each lighting a pair of milled slots (user, 2026-11-28: diffused,
# LED beside its slots, never under them). One daisy chain per tile, so no chip selects: the
# chain's data is the shared MOSI, which U7 (74AHCT1G08, 5 V, also the 3.3 -> 5 V level shift)
# passes only while U3's GPB1 (LED_EN, pulled down by R17) is high AND the expander is not
# selected (U8: LED_EN AND EXP_CS). So the expander write that clears LED_EN never reaches the
# LEDs. Firmware: set LED_EN, send the frame as SPI bytes with every chip select high, clear
# LED_EN; never run a reader transfer while LED_EN is set.
LED_TILES = {"A1-D4", "E1-H4", "E5-H8", "A5-D8"}   # tiles whose LEDs are placed (the other three copied from A1-D4, 2026-12-05)
LED_SLOTS = False                   # milled light slots: removed (user, 2026-11-28: no holes; the light
#   path through the board is being worked out separately). The LEDs keep the positions the
#   slot geometry below gave them.
# Light path (user, 2026-11-28, after the mock-ups): 0.5 mm PLATED slits along the octagon rims,
# dashed (SLIT_DASH long, SLIT_GAP apart, SLIT_CORNER clear of each octagon corner), drawn as
# unnumbered PTH oval pads whose copper ring (SLIT_RING, JLC's PTH minimum is 0.2) stays under
# the black mask (mask opening = the hole). Light squares: slit centred in a black rim RIM_W wide.
# Dark squares: slit just inside the white rim (SLIT_HUG of black between them). Inner (36 mm)
# rim: E, W and the 4 diagonals (N/S are blocked by the reader cell above and the coil's own
# leads); outer (42 mm) rim: the 4 diagonals (its flats lie on the square's inset ring).
# The rims are RIM_W wide on both colours on these tiles. place_slits.py builds them.
LED_SLITS = True
SLIT_W, SLIT_DASH, SLIT_GAP, SLIT_CORNER, SLIT_RING, SLIT_HUG = 0.5, 2.0, 1.25, 1.2, 0.25, 0.25
# (dash = centre-line length: the hole is DASH + SLIT_W long, its copper DASH + SLIT_W + 2 SLIT_RING; GAP 1.25 leaves
#  0.25 mm of copper clearance between neighbouring dashes)
RIM_W = 0.8
SLIT_SIDES_IN = (0, 45, 135, 180, 225, 315)       # side normals, deg, page (y down): 0 E, 90 S
SLIT_SIDES_OUT = (45, 135, 225, 315)
SLIT_OUTER_N = 3          # outer diagonals: only the 3 middle dashes (centred on the LED; the end ones
#   meet the reader cell of the square above on most squares, so they go everywhere, for one pattern)
LED_SHEET = "LEDs"
LED_SD, LED_SLOT_L, LED_SLOT_G, LED_E = 19.5, 4.5, 2.0, 2.0   # slot line from coil centre (between the
#   36 and 42 mm octagon rims), slot length, bridge between the 2 slots, LED lens face to slot line
LED_CORNERS = {1: (-1, -1), 2: (1, -1), 3: (1, 1), 4: (-1, 1)}   # k: NW, NE, SE, SW (tile page, y down)
LED_CORNER_NAME = {1: "NW", 2: "NE", 3: "SE", 4: "SW"}
# chain order: grid points (square corners, i = column west->east, j = row north->south) in a
# spiral out from the tile's centre junction, where U3 and the gate sit
LED_SPIRAL = [(2, 2), (2, 1), (3, 1), (3, 2), (3, 3), (2, 3), (1, 3), (1, 2), (1, 1), (1, 0), (2, 0),
              (3, 0), (4, 0), (4, 1), (4, 2), (4, 3), (4, 4), (3, 4), (2, 4), (1, 4), (0, 4), (0, 3),
              (0, 2), (0, 1), (0, 0)]


def led_ref(n, k):
    return f"D{n}{k:02d}"


def led_cap_ref(n, k):
    return f"C{n}{40 + k}"


def led_slot_ref(n, k):
    return f"SL{n}{k:02d}"


def tile_name(c, r):
    return next(n for n, cc, rr in TILES if (cc, rr) == (c, r))


def led_inner_corner(c, r):
    """Tile page point of the board's centre (the tile's inner corner, where J3 and the post are)."""
    return (OFF + TILE if c == 0 else OFF, OFF if r == 1 else OFF + TILE)


def led_pos(cx, cy, k, d):
    sx, sy = LED_CORNERS[k]
    s = 0.5 ** 0.5
    return (cx + sx * s * d, cy + sy * s * d)


def led_skip(c, r):
    """{(n, k)}: the corner at the board centre has no LED (J3's pads sit where its slots would go)."""
    ix, iy = led_inner_corner(c, r)
    return {(n, k) for n, sq, cx, cy in tile_squares(c, r) for k, (sx, sy) in LED_CORNERS.items()
            if abs(cx + 25 * sx - ix) < 0.01 and abs(cy + 25 * sy - iy) < 0.01}


# Junction walk for the data chain (2026-11-28, for the routing): junctions (i, j) = (column, row) of the
# tile's square-corner grid, 0..4 west -> east and north -> south. The chain goes junction to junction
# along the vertical streets (beside the SPI bundles) and only along a row where that row's lanes are
# open. A1-D4: band 2's lanes (rank 3/2; U4's chip selects run along them) are closed; the street
# between the centre junctions (2,2)-(2,3) is full on both layers; U5's junction (4,1) and (4,2) are
# dead ends; and in the centre junction (2,2) only the chain itself can cross the bus between its east
# and west halves, and the street above it (the gate, the bead FB4, the bus) holds only two data lines
# and the 5 V. So LED_DIN goes north from the gate to (2,1), the chain tours the tile, and it comes back
# down that street to finish with (2,2)'s east and then west LEDs.
# An entry (i, j, "E"/"W") takes only that half's LEDs; LED_ROOM_ORDER fixes an order where needed.
# A junction's LEDs are taken at its first visit. Tiles not listed use the row-by-row order.
LED_WALK = {"A1-D4": [(2, 1), (1, 1), (1, 0), (0, 0), (0, 1), (0, 2), (0, 3), (0, 4), (1, 4), (1, 3), (1, 2), (1, 3),
                      (2, 3), (2, 4), (3, 4), (4, 4), (4, 3), (4, 2), (4, 3), (3, 3), (3, 2), (3, 1), (4, 1), (3, 1),
                      (3, 0), (2, 0), (2, 1), (2, 2, "E"), (2, 2, "W")]}
LED_ROOM_ORDER = {"A1-D4": {(2, 1): ["C3NW", "C4SW", "B4SE", "B3NE"],   # LED_DIN comes up the east side
                            (2, 2, "E"): ["C3SW", "C2NW"],     # in from the north
                            (2, 2, "W"): ["B2NE", "B3SE"]}}     # B3 SE is reached only past B2 NE


def led_chain(c, r):
    """[(n, square, k)] in chain order (first = fed by U7 through R16).

    LED_WALK tiles: junction by junction along the walk, each junction's LEDs in the order that
    makes the shortest path from where the chain comes in to where it goes next. Other tiles: row
    by row, the top row east -> west, the next west -> east and so on."""
    import itertools
    sq = tile_squares(c, r)
    skip = led_skip(c, r)
    d = LED_SD + LED_E + 0.8
    leds = [(n, s, k, led_pos(cx, cy, k, d)) for n, s, cx, cy in sq for k in LED_CORNERS if (n, k) not in skip]
    walk = LED_WALK.get(tile_name(c, r))
    if not walk:
        rows = {}
        for n, s, k, (x, y) in leds:
            rows.setdefault(round(y, 1), []).append((x, n, s, k))
        out = []
        for i, y in enumerate(sorted(rows)):
            out += [(n, s, k) for _, n, s, k in sorted(rows[y], reverse=(i % 2 == 0))]
        return out
    xs = sorted({round(cx + 25 * s_, 3) for _, _, cx, _ in sq for s_ in (-1, 1)})
    ys = sorted({round(cy + 25 * s_, 3) for _, _, _, cy in sq for s_ in (-1, 1)})
    room = {}
    for n, s, k, p in leds:
        cx, cy = next((cx, cy) for nn, _, cx, cy in sq if nn == n)
        sx, sy = LED_CORNERS[k]
        ij = (xs.index(round(cx + 25 * sx, 3)), ys.index(round(cy + 25 * sy, 3)))
        room.setdefault(ij, []).append((n, s, k, p))
        room.setdefault(ij + ("E" if sx < 0 else "W",), []).append((n, s, k, p))   # LED west of its junction = "W"
    dist = lambda a, b: ((a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2) ** 0.5
    fixed = LED_ROOM_ORDER.get(tile_name(c, r), {})
    out, taken, last = [], set(), None
    for wi, q in enumerate(walk):
        cand = [x for x in room.get(tuple(q), []) if (x[0], x[2]) not in taken]
        if not cand:
            continue
        nxt = next(((xs[w[0]], ys[w[1]]) for w in walk[wi + 1:] if w[:2] != q[:2]), None)
        here = (xs[q[0]], ys[q[1]])
        start = last or here
        if tuple(q) in fixed:
            name = {f"{s}{LED_CORNER_NAME[k]}": (n, s, k, p) for n, s, k, p in cand}
            best = [name[x] for x in fixed[tuple(q)]]
        else:
            best = min(itertools.permutations(cand), key=lambda p_: dist(start, p_[0][3])
                       + sum(dist(a[3], b[3]) for a, b in zip(p_, p_[1:])) + (dist(p_[-1][3], nxt) if nxt else 0))
        out += [(n, s, k) for n, s, k, _ in best]
        taken |= {(n, k) for n, s, k, _ in best}
        last = best[-1][3]
    assert len(out) == len(leds), (len(out), len(leds))
    return out


# LED 5 V by band (the bands are the pour's comb teeth between two rows of coil slots, 0 = top).
# A 5 V net may not cross a slot line west of a coil with caps on both sides (at 13.56 MHz it would
# ring the coils east of the crossing, see AGENTS.md *Power across the pour slots*): each group of
# LEDs that can share one run gets its own net, fed through a ferrite bead (LED_BEADS) sitting where
# its feed leaves the band it comes from. A feed may run through other bands as long as it carries no
# cap there; crossings east of every coil (the strip along the tile's east edge) ring nothing.
# A1-D4: band 0 drops to the north-edge +5V run; band 1 hangs on FB1 at the west border; bands 3-4
# and band 2's east junction share 5V_B3, fed from J2's +5V by FB6 down the west border (their east
# ends meet in the east strip); band 2's other junctions are closed in by the reader rows (U4's chip
# selects run along them), so each has its own bead from the band beside it. '=' = global net.
LED_5V = {"A1-D4": {0: "=+5V", 1: "=5V_B1", 2: "=5V_B3", 3: "=5V_B3", 4: "=5V_B3"}}
# (band, junction column 0..4 west -> east) -> net, overriding LED_5V
LED_5V_ROOM = {"A1-D4": {(2, 0): "=5V_B2A", (2, 1): "=5V_B2B", (2, 2): "=5V_B2C", (2, 3): "=5V_B2D"}}
# bead ref -> (from net, to net); positions in led_layout.json "beads"
LED_BEADS = {"A1-D4": {"FB1": ("=+5V", "=5V_B1"), "FB2": ("=5V_B3", "=5V_B2A"), "FB3": ("=5V_B3", "=5V_B2B"),
                       "FB4": ("=5V_B1", "=5V_B2C"), "FB5": ("=5V_B3", "=5V_B2D"), "FB6": ("=+5V", "=5V_B3")}}
LED_GATE_5V = {t: "5V_FB2" for t in ("A1-D4", "E1-H4", "E5-H8", "A5-D8")}   # U7 (the 5 V AND / level shifter) and C12: behind bead FB2 on every tile (2026-12-05)
BEAD = ("Device:FerriteBead", "L_0603_1608Metric", "600R@100MHz 1.3A", "C85833")   # Murata BLM18KG601SN1D


def led_5v(c, r, n, k):
    """the 5 V net (with '=' for global) of LED (n, k)"""
    tile = tile_name(c, r)
    sq = tile_squares(c, r)
    cx, cy = next((cx, cy) for nn, _, cx, cy in sq if nn == n)
    sx, sy = LED_CORNERS[k]
    band = led_band(c, r, cy + sy * 15)
    cols = sorted({round(x + 25 * s_, 2) for _, _, x, _ in sq for s_ in (-1, 1)})
    col = cols.index(round(cx + 25 * sx, 2))
    return LED_5V_ROOM.get(tile, {}).get((band, col)) or LED_5V.get(tile, {}).get(band, "=+5V")


def led_band(c, r, y):
    """band (0 = top) of a point y on the tile page: number of coil rows above it"""
    return sum(1 for cy in sorted({cy for _, _, _, cy in tile_squares(c, r)}) if cy < y)


def led_parts(c, r):
    """Parts of the LED sheet: the chained LEDs and a 100 nF cap at each. Nets: '=' prefix = global."""
    chain = led_chain(c, r)
    parts = []
    for i, (n, sq, k) in enumerate(chain):
        din = "=LED_DIN" if i == 0 else f"LD{i:02d}"
        dout = f"LD{i + 1:02d}" if i + 1 < len(chain) else None
        v5 = led_5v(c, r, n, k)
        pins = {"1": din, "2": v5, "4": "=GND"}
        if dout:
            pins["3"] = dout
        col, row = i % 8, i // 8
        x, y = 30 + 48 * col, 45 + 30 * row
        parts.append(_part(led_ref(n, k), "ChessBoard:SK6812SIDE-A", "LED_SK6812SIDE-A",
                           "SK6812SIDE-A", pins, (x, y), "C5378721"))
        parts.append(_part(led_cap_ref(n, k), "Device:C", _C, "100n", {"1": v5, "2": "=GND"},
                           (x + 17.78, y), "C1525"))
    for i, (ref, (a, b)) in enumerate(sorted(LED_BEADS.get(tile_name(c, r), {}).items())):
        parts.append(_part(ref, BEAD[0], BEAD[1], BEAD[2], {"1": a, "2": b}, (30 + 48 * i, 45 + 30 * 9), BEAD[3]))
    return parts


def led_root_parts():
    P = _part
    return [
        P("U8", "74xGxx:74LVC1G08", "SOT-23-5", "74LVC1G08GV",
          {"1": "LED_EN", "2": "EXP_CS", "3": "GND", "4": "LED_GATE", "5": "+3V3"}, (205, 200), "C19829591"),
        P("U7", "74xGxx:74AHCT1G08", "SOT-23-5", "74AHCT1G08GV",
          {"1": "MOSI", "2": "LED_GATE", "3": "GND", "4": "LED_DO", "5": "+5V"}, (245, 200), "C52140418"),
        P("R16", "Device:R", _R, "33R", {"1": "LED_DO", "2": "LED_DIN"}, (275, 200)),
        P("R17", "Device:R", _R, "100k", {"1": "LED_EN", "2": "GND"}, (190, 225)),
        P("C13", "Device:C", _C, "100n", {"1": "+3V3", "2": "GND"}, (205, 225)),
        P("C12", "Device:C", _C, "100n", {"1": "+5V", "2": "GND"}, (245, 225)),
    ]


# ---------------------------------------------------------------- UUIDs
NS = uuid.UUID("74696c65-2072-6561-6465-727320636865")


def uid(tile, *k):
    return str(uuid.uuid5(NS, "/".join((tile,) + k)))


def root_uuid(tile):
    return uid(tile, "root")


def sheet_uuid(tile, sq):
    return uid(tile, "sheet", sq)


def inst_path(tile, sq=None):
    """Schematic instance path of a sheet: /<root> or /<root>/<sheet>."""
    return f"/{root_uuid(tile)}" + (f"/{sheet_uuid(tile, sq)}" if sq else "")


def symbol_uuid(tile, sq, ref):
    return uid(tile, "s", inst_path(tile, sq), ref)


def fp_path(tile, sq, ref):
    """Board footprint path that links it to its symbol (root uuid left out)."""
    return (f"/{sheet_uuid(tile, sq)}" if sq else "") + f"/{symbol_uuid(tile, sq, ref)}"
