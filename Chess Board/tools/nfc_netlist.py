"""The NFC 2x2 test board's circuit: the single source for parts, values and nets.

Plain Python, no KiCad imports. Read by:
  make_nfc_sch.py   -> writes the schematic (what KiCad and the user work from)
  make_nfc_test.py  -> places the reader parts on the board with the same
                       references and nets, so "Update PCB from Schematic"
                       links them instead of adding duplicates

A part is a dict:
  ref   reference (reader parts get the square's number in front: C3 -> C103)
  sym   schematic symbol, 'Library:Name'
  fp    footprint name in the ChessBoard library
  val   value
  pins  {pin number: net}. Reader nets: '=X' is the board-wide net X, anything
        else is local to that reader (KiCad names it /A1/X). '{sq}' becomes the
        square name. Root nets are all board-wide.
  at    schematic position in mm
  uv    (reader only) board position: mm from the top-centre of the reader
        area (u east, v south), and angle in degrees

Values on the antenna path are ST's X-NUCLEO-NFC09A1 demo-board values
(data brief DB4913, in datasheets/). They are STARTING POINTS: measure the
real coil with a VNA and recompute with ST's matching tool (AN6065).
"""
C, R, IND = "C_0402_1005Metric", "R_0402_1005Metric", "L_0603_1608Metric"
C0603 = "C_0603_1608Metric"
QFN, XTAL = "QFN-24-1EP_4x4mm_P0.5mm_EP2.7x2.7mm", "Crystal_SMD_2016-4Pin_2.0x1.6mm"
G = "=GND"

SQUARES = ["A2", "B2", "A1", "B1"]          # reader 1..4, in board order (row 0 = north)


def _p(ref, sym, fp, val, pins, at, uv=None):
    return dict(ref=ref, sym=sym, fp=fp, val=val, pins=pins, at=at, uv=uv)


def _reader():
    parts = [
        _p("U1", "ChessBoard:ST25R100", QFN, "ST25R100", {
            "1": "=IRQ_{sq}", "2": "=MISO", "3": "=+3V3", "4": G, "5": "VDD_D", "6": "VDD_AM",
            "7": "=+3V3", "8": "VDD_DR", "9": "RFO1", "10": "RFO2", "11": G,
            "14": "VDD_A", "15": "AGD", "16": "RFI1", "17": "RFI2", "18": G,
            "19": "XTI", "20": "XTO", "21": "=RD_RESET", "22": "=BSS_{sq}", "23": "=MOSI",
            "24": "=SCLK", "25": G},                    # 12, 13 (TAD2, TAD1): not connected
           (70, 100), (0, 13.0, 0)),
        _p("Y1", "Device:Crystal_GND24", XTAL, "27.12MHz", {"1": "XTI", "2": G, "3": "XTO", "4": G},
           (50, 170), (4.8, 15.6, 0)),
        _p("C1", "Device:C", C, "10p", {"1": "XTI", "2": G}, (30, 170), (7.6, 14.9, 0)),
        _p("C2", "Device:C", C, "10p", {"1": "XTO", "2": G}, (70, 170), (7.6, 16.5, 0)),
        _p("AE1", "ChessBoard:NFC_Coil", "NFC_Coil_Pads", "COIL ~0.85uH", {"1": "ANT", "2": "ANT"},
           (270, 100), (0, 1.5, 0)),
    ]
    # antenna path: side 1 from RFO1 (west), side 2 from RFO2 (east)
    path = [  # ref stem, symbol, footprint, value, pins, u, v
        ("L", "Device:L", IND, "270n", ("RFO{s}", "EMC{s}"), 0.9, 8.3),       # EMC filter
        ("C", "Device:C", C, "270p", ("EMC{s}", G), 4.2, 6.5),                 #   ~18.6 MHz
        ("C", "Device:C", C, "47p", ("EMC{s}", "MAT{s}"), 2.3, 6.5),           # series match
        ("C", "Device:C", C, "150p", ("MAT{s}", G), 4.2, 3.9),                 # parallel match
        ("C", "Device:C", C, "10p", ("MAT{s}", G), 6.1, 3.9),                  #   trim
        ("R", "Device:R", R, "2R2", ("MAT{s}", "ANT"), 2.3, 3.9),              # Q damping
        ("C", "Device:C", C, "12p", ("MAT{s}", "RFI{s}"), 8.0, 3.9),           # receive divider
        ("C", "Device:C", C, "130p", ("RFI{s}", G), 8.0, 6.5),
    ]
    num = {"C": 2, "L": 0, "R": 0}
    x = 120
    for stem, sym, fp, val, (n1, n2), u, v in path:
        for s, sign in ((1, -1), (2, 1)):
            num[stem] += 1
            parts.append(_p(f"{stem}{num[stem]}", sym, fp, val,
                            {"1": n1.format(s=s), "2": n2.format(s=s)}, (x, 50), (sign * u, v, 90)))
            x += 10.16
    # supply decoupling: bulk + 10 nF per pin (ST datasheet 5.3 and demo board)
    # Each pair sits beside the pin it serves (chip at 0, 13.0: pins 1-6 west,
    # 7-12 north, 13-18 east, 19-24 south). Pads of different parts are kept
    # about 1 mm apart so a via fits between them: the first, tighter layout
    # could not be routed.
    rails = [  # net, bulk value, bulk (u, v, angle), 10n (u, v, angle)
        ("=+3V3", "2.2u", (-10.2, 8.75, 0), (-5.4, 8.75, 0)),         # pin 7
        ("VDD_DR", "2.2u", (-7.8, 8.75, 0), (-3.0, 8.75, 0)),        # pin 8
        ("VDD_D", "2.2u", (-5.5, 13.0, 90), (-3.86, 13.0, 90)),      # pin 5
        ("VDD_AM", "2.2u", (-5.5, 10.6, 90), (-3.86, 10.6, 90)),     # pin 6
        ("VDD_A", "2.2u", (5.5, 10.6, 90), (3.86, 10.6, 90)),        # pin 14
        ("AGD", "1u", (5.5, 13.0, 90), (3.86, 13.0, 90)),            # pin 15
        ("=+3V3", "1u", (-5.5, 15.4, 90), (-3.86, 15.4, 90)),        # pin 3
    ]
    x = 120
    for net, bulk, uv_bulk, uv_10n in rails:
        for val, uv in ((bulk, uv_bulk), ("10n", uv_10n)):
            num["C"] += 1
            parts.append(_p(f"C{num['C']}", "Device:C", C, val, {"1": net, "2": G}, (x, 150), uv))
            x += 10.16
    return parts


READER = _reader()

# ---------------------------------------------------------------- root sheet
# STM32G070RBT6 + power + headers. Not placed on the board by the generator:
# "Update PCB from Schematic" adds these footprints for hand placement.
_mcu = {"8": "+3V3", "6": "+3V3", "7": "+3V3", "9": "GND", "12": "NRST",
        "22": "SCLK", "23": "MISO", "24": "MOSI",                 # PA5/6/7 = SPI1
        "36": "RD_RESET",                                         # PA8
        "19": "VCP_TX", "20": "VCP_RX",                           # PA2/PA3 = USART2
        "21": "LED",                                              # PA4
        "45": "SWDIO", "46": "SWCLK"}                             # PA13, PA14-BOOT0
for _pin, _sq in zip(("27", "28", "29", "30"), SQUARES):          # PB0, PB1, PB2, PB10
    _mcu[_pin] = f"BSS_{_sq}"
for _pin, _sq in zip(("57", "58", "59", "60"), SQUARES):          # PB3..PB6
    _mcu[_pin] = f"IRQ_{_sq}"

ROOT = [
    _p("U1", "MCU_ST_STM32G0:STM32G070RBTx", "LQFP-64_10x10mm_P0.5mm", "STM32G070RBT6", _mcu, (110, 120)),
    _p("C1", "Device:C", C, "100n", {"1": "+3V3", "2": "GND"}, (40, 250)),      # VDD
    _p("C2", "Device:C", C0603, "4.7u", {"1": "+3V3", "2": "GND"}, (52.7, 250)),
    _p("C3", "Device:C", C, "100n", {"1": "+3V3", "2": "GND"}, (65.4, 250)),    # VREF+
    _p("C4", "Device:C", C, "100n", {"1": "NRST", "2": "GND"}, (78.1, 250)),
    # 5 V in (USB-C, power only) and the 3.3 V linear regulator
    _p("J2", "Connector:USB_C_Receptacle_PowerOnly_6P", "USB_C_Receptacle_GCT_USB4125-xx-x_6P_TopMnt_Horizontal",
       "USB-C 5V", {"A9": "+5V", "B9": "+5V", "A12": "GND", "B12": "GND", "S1": "GND",
                    "A5": "CC1", "B5": "CC2"}, (200, 225)),
    _p("R1", "Device:R", R, "5k1", {"1": "CC1", "2": "GND"}, (240, 250)),
    _p("R2", "Device:R", R, "5k1", {"1": "CC2", "2": "GND"}, (252.7, 250)),
    _p("C5", "Device:C", C0603, "10u", {"1": "+5V", "2": "GND"}, (90.8, 250)),
    _p("U2", "Regulator_Linear:AP7361C-33E", "SOT-223-3_TabPin2", "AP7361C-33E",
       {"1": "+5V", "2": "GND", "3": "+3V3"}, (230, 150)),
    _p("C6", "Device:C", C0603, "1u", {"1": "+5V", "2": "GND"}, (103.5, 250)),
    _p("C7", "Device:C", C0603, "4.7u", {"1": "+3V3", "2": "GND"}, (116.2, 250)),
    _p("C8", "Device:C", C0603, "10u", {"1": "+3V3", "2": "GND"}, (128.9, 250)),
    # ST-Link (STDC14, Samtec FTSH-107-01-L-DV-K): SWD + virtual COM port
    _p("J1", "Connector:Conn_ST_STDC14", "PinHeader_2x07_P1.27mm_Vertical_SMD", "STDC14",
       {"3": "+3V3", "4": "SWDIO", "6": "SWCLK", "12": "NRST", "5": "GND", "7": "GND", "11": "GND",
        "13": "VCP_RX", "14": "VCP_TX"}, (210, 70)),   # 13 = probe out -> MCU RX, 14 = probe in <- MCU TX
    _p("D1", "Device:LED", "LED_0603_1608Metric", "LED", {"2": "LED", "1": "LED_K"}, (290, 60)),
    _p("R3", "Device:R", R, "1k", {"1": "LED_K", "2": "GND"}, (265.4, 250)),
]
ROOT_FLAGS = ["GND", "+5V"]         # nets that need a PWR_FLAG for ERC

FOOTPRINT_SOURCES = {      # stock library folder each footprint is copied from
    "LQFP-64_10x10mm_P0.5mm": "Package_QFP", "SOT-223-3_TabPin2": "Package_TO_SOT_SMD",
    "USB_C_Receptacle_GCT_USB4125-xx-x_6P_TopMnt_Horizontal": "Connector_USB",
    "SolderJumper-3_P1.3mm_Bridged12_RoundedPad1.0x1.5mm": "Jumper",
    "PinHeader_2x07_P1.27mm_Vertical_SMD": "Connector_PinHeader_1.27mm",
    "LED_0603_1608Metric": "LED_SMD", C0603: "Capacitor_SMD",
    C: "Capacitor_SMD", R: "Resistor_SMD", IND: "Inductor_SMD", XTAL: "Crystal",
    QFN: "Package_DFN_QFN",
}


# Pins left open on purpose: {part ref: {pin number: pin name}}. KiCad names
# such a net unconnected-(U101-TAD2-Pad12); the board uses the same name.
READER_NC = {"U1": {"12": "TAD2", "13": "TAD1"}}


def reader_ref(n, ref):
    """'C3' on reader n -> 'C103' (n = 1..4)."""
    stem = ref.rstrip("0123456789")
    return f"{stem}{n}{int(ref[len(stem):]):02d}"


def reader_net(n, net):
    """Board/KiCad net name for a reader pin's net code."""
    sq = SQUARES[n - 1]
    return net[1:].format(sq=sq) if net[0] == "=" else f"/{sq}/{net}"
