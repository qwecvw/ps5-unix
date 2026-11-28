#!/usr/bin/env python3
"""Generate crafted TrueType fonts for OOB read testing on PS5 WebKit."""
import struct
import os

OUT = os.path.join(os.path.dirname(__file__), "crafted")
os.makedirs(OUT, exist_ok=True)

def u16(v): return struct.pack(">H", v & 0xFFFF)
def s16(v): return struct.pack(">h", v)
def u32(v): return struct.pack(">I", v & 0xFFFFFFFF)
def tag(s): return s.encode("ascii")

def checksum(data):
    while len(data) % 4: data += b'\x00'
    s = 0
    for i in range(0, len(data), 4):
        s += struct.unpack(">I", data[i:i+4])[0]
    return s & 0xFFFFFFFF

def make_name_table():
    """Minimal name table with font name."""
    name = b"CraftedFont"
    records = []
    for nameID in [1, 2, 4, 6]:  # family, style, full, postscript
        records.append(struct.pack(">HHHHHH",
            3, 1, 0x0409, nameID, len(name), len(records) * len(name)))
    string_data = name * 4
    return struct.pack(">HHH", 0, len(records), 6 + len(records) * 12) + b''.join(records) + string_data

def make_cmap_table():
    """Minimal cmap: map 'A' (0x41) to glyph 1."""
    # Format 4 subtable
    seg_count = 2  # one segment + sentinel
    search_range = 4
    entry_sel = 1
    range_shift = 0

    # Segment: char 0x41 -> glyph 1 (delta = -0x40 = 0xFFC0)
    end_codes = u16(0x41) + u16(0xFFFF)
    start_codes = u16(0x41) + u16(0xFFFF)
    id_deltas = s16(-0x40) + s16(1)
    id_range_offsets = u16(0) + u16(0)

    subtable = struct.pack(">HHHHH",
        4,  # format
        14 + seg_count * 8,  # length
        0,  # language
        seg_count * 2,  # segCountX2
        search_range
    ) + u16(entry_sel) + u16(range_shift)
    subtable += end_codes + u16(0) + start_codes + id_deltas + id_range_offsets

    header = struct.pack(">HH", 0, 1)  # version, numTables
    encoding = struct.pack(">HHI", 3, 1, 12)  # platformID, encodingID, offset
    return header + encoding + subtable

def make_simple_glyph():
    """Simple triangle glyph for 'A': 3 points."""
    num_contours = 1
    xmin, ymin, xmax, ymax = 0, 0, 500, 700

    end_pts = u16(2)  # end point of contour 0 = index 2 (3 points)
    inst_len = u16(0)

    # Flags: 3 points, all on-curve (bit 0), x and y are bytes (bits 1,2,4)
    # Flag byte: 0x37 = on-curve + x-short-positive + y-short-positive
    flags = bytes([0x37, 0x37, 0x27])  # last: y-negative

    # X coords (deltas, as bytes since x-short set)
    x_coords = bytes([0, 250, 250])  # 0, 250, 500 -> delta 0, 250, 250
    # Actually need: point0=(0,0), point1=(250,700), point2=(500,0)
    # X deltas: 0, 250, 250 (all positive)
    # Y deltas: 0, 700, -700
    # For y-short: 700 doesn't fit in byte. Use word.

    # Simpler: use word format for all coords
    flags = bytes([0x01, 0x01, 0x01])  # on-curve, no short flags
    x_coords = s16(0) + s16(250) + s16(250)   # deltas
    y_coords = s16(0) + s16(700) + s16(-700)   # deltas

    glyph = struct.pack(">hhhHH", num_contours, xmin, ymin, xmax, ymax)
    glyph += end_pts + inst_len + flags + x_coords + y_coords
    return glyph

def build_font(glyf_data, loca_offsets, num_glyphs=2, corrupt_type=None):
    """Build a minimal TrueType font."""

    # head table
    head = struct.pack(">IIIIHHqq",
        0x00010000, 0x5F0F3CF5, 0, 0x5F0F3CF5,  # version, revision, checksum, magic
        11, 2048,  # flags, unitsPerEm
        0, 0  # created, modified
    ) + s16(0) + s16(0) + s16(500) + s16(700)  # xMin,yMin,xMax,yMax
    head += u16(0) + u16(2) + s16(0)  # macStyle, lowestRecPPEM, fontDirectionHint
    head += s16(1) + s16(0)  # indexToLocFormat=1 (long), glyphDataFormat

    # hhea table
    hhea = struct.pack(">IhhhHhhhhhhhhhhhH",
        0x00010000,  # version
        700, -200, 0,  # ascent, descent, lineGap
        600,  # advanceWidthMax
        0, 0,  # minLSB, minRSB
        600,  # xMaxExtent
        1, 0,  # caretSlopeRise, Run
        0, 0, 0, 0, 0,  # reserved
        0,  # metricDataFormat
        num_glyphs  # numHMetrics
    )

    # hmtx table
    hmtx = b''
    for i in range(num_glyphs):
        hmtx += u16(600) + s16(0)  # advWidth, lsb

    # maxp table
    maxp = u32(0x00010000) + u16(num_glyphs)
    maxp += u16(3) + u16(1) + u16(1) + u16(3)  # maxPoints, maxContours, maxCompositePoints, maxCompositeContours, maxZones
    maxp += u16(0) + u16(0) + u16(0) + u16(0)  # maxTwilightPoints, maxStorage, maxFunctionDefs, maxInstructionDefs
    maxp += u16(0) + u16(0) + u16(0) + u16(0)  # maxStackElements, maxSizeOfInstructions, maxComponentElements, maxComponentDepth

    # post table
    post = u32(0x00030000) + u32(0) + s16(0) + s16(0)  # format 3, italicAngle, underline
    post += u32(0) + u32(0) + u32(0) + u32(0)  # isFixedPitch, minMemType42...

    # name table
    name_table = make_name_table()

    # cmap table
    cmap_table = make_cmap_table()

    # loca table (long format)
    loca = b''
    for off in loca_offsets:
        loca += u32(off)

    # Build table directory
    tables = {
        b'cmap': cmap_table,
        b'glyf': glyf_data,
        b'head': head,
        b'hhea': hhea,
        b'hmtx': hmtx,
        b'loca': loca,
        b'maxp': maxp,
        b'name': name_table,
        b'post': post,
    }

    num_tables = len(tables)
    # Offset table
    offset_table = struct.pack(">IHHHH",
        0x00010000,  # sfVersion
        num_tables,
        128, 3, num_tables * 16 - 128  # searchRange, entrySelector, rangeShift (approx)
    )

    # Calculate offsets
    dir_offset = 12 + num_tables * 16
    table_entries = []
    table_data = b''

    for tbl_tag in sorted(tables.keys()):
        data = tables[tbl_tag]
        # Pad to 4 bytes
        padded = data + b'\x00' * (4 - len(data) % 4) if len(data) % 4 else data
        entry = tbl_tag + u32(checksum(padded)) + u32(dir_offset + len(table_data)) + u32(len(data))
        table_entries.append(entry)
        table_data += padded

    font = offset_table + b''.join(table_entries) + table_data
    return font

def gen_valid():
    """Generate a valid minimal font."""
    # Glyph 0: .notdef (empty)
    notdef = struct.pack(">hhhHH", 0, 0, 0, 0, 0)  # 0 contours
    while len(notdef) % 4: notdef += b'\x00'

    # Glyph 1: 'A' triangle
    glyph_a = make_simple_glyph()
    while len(glyph_a) % 4: glyph_a += b'\x00'

    glyf = notdef + glyph_a
    loca = [0, len(notdef), len(glyf)]  # 3 entries for 2 glyphs

    return build_font(glyf, loca, num_glyphs=2)

def gen_loca_oob():
    """Font with loca pointing past glyf table end."""
    notdef = struct.pack(">hhhHH", 0, 0, 0, 0, 0)
    while len(notdef) % 4: notdef += b'\x00'

    glyph_a = make_simple_glyph()
    while len(glyph_a) % 4: glyph_a += b'\x00'

    glyf = notdef + glyph_a
    # Point glyph 1 past the end of glyf table
    loca = [0, len(glyf) + 1000, len(glyf) + 2000]

    return build_font(glyf, loca, num_glyphs=2)

def gen_contour_oob():
    """Font with wrong contour count — more points than data."""
    notdef = struct.pack(">hhhHH", 0, 0, 0, 0, 0)
    while len(notdef) % 4: notdef += b'\x00'

    # Glyph claims 5 contours but has data for only 1
    num_contours = 5
    glyph_a = struct.pack(">hhhHH", num_contours, 0, 0, 500, 700)
    glyph_a += u16(2)  # endPt of first contour (3 points)
    # Missing endPts for contours 2-5 — will read garbage
    glyph_a += u16(0)  # instructionLength
    glyph_a += bytes([0x01, 0x01, 0x01])  # flags for 3 points
    glyph_a += s16(0) + s16(250) + s16(250)
    glyph_a += s16(0) + s16(700) + s16(-700)
    while len(glyph_a) % 4: glyph_a += b'\x00'

    glyf = notdef + glyph_a
    loca = [0, len(notdef), len(glyf)]

    return build_font(glyf, loca, num_glyphs=2)

def gen_hmtx_short():
    """Font with more glyphs than hmtx entries."""
    notdef = struct.pack(">hhhHH", 0, 0, 0, 0, 0)
    while len(notdef) % 4: notdef += b'\x00'

    glyph_a = make_simple_glyph()
    while len(glyph_a) % 4: glyph_a += b'\x00'

    glyf = notdef + glyph_a
    loca = [0, len(notdef), len(glyf)]

    # Build font with numGlyphs=10 but only 2 actual glyphs
    font = build_font(glyf, loca, num_glyphs=2)

    # Patch maxp.numGlyphs to 10 (but only 2 hmtx entries exist)
    # Find maxp table
    num_tables = struct.unpack(">H", font[4:6])[0]
    for i in range(num_tables):
        entry_off = 12 + i * 16
        tbl_tag = font[entry_off:entry_off+4]
        if tbl_tag == b'maxp':
            tbl_offset = struct.unpack(">I", font[entry_off+8:entry_off+12])[0]
            # Patch numGlyphs at offset +4
            font = font[:tbl_offset+4] + u16(10) + font[tbl_offset+6:]
            break

    return font

def gen_negative_contours():
    """Font with negative contour count (composite marker) but invalid component data."""
    notdef = struct.pack(">hhhHH", 0, 0, 0, 0, 0)
    while len(notdef) % 4: notdef += b'\x00'

    # Composite glyph: contours = -1
    glyph_a = struct.pack(">hhhHH", -1, 0, 0, 500, 700)
    # Component: flags + glyphIndex + args
    # flags: 0x0027 = ARG_1_AND_2_ARE_WORDS | ARGS_ARE_XY_VALUES | MORE_COMPONENTS(bit5=0 so last)
    # Actually let's have MORE_COMPONENTS set to cause reading past data
    flags = 0x0023  # ARGS_ARE_WORDS | ARGS_ARE_XY | MORE_COMPONENTS
    glyph_a += u16(flags) + u16(0)  # glyphIndex=0 (.notdef)
    glyph_a += s16(0) + s16(0)  # dx, dy
    # MORE_COMPONENTS is set but no more data follows — OOB read for next component
    while len(glyph_a) % 4: glyph_a += b'\x00'

    glyf = notdef + glyph_a
    loca = [0, len(notdef), len(glyf)]

    return build_font(glyf, loca, num_glyphs=2)

def gen_huge_points():
    """Font with maxPoints set very high."""
    notdef = struct.pack(">hhhHH", 0, 0, 0, 0, 0)
    while len(notdef) % 4: notdef += b'\x00'

    glyph_a = make_simple_glyph()
    while len(glyph_a) % 4: glyph_a += b'\x00'

    glyf = notdef + glyph_a
    loca = [0, len(notdef), len(glyf)]

    font = build_font(glyf, loca, num_glyphs=2)

    # Patch maxp.maxPoints to 65535
    num_tables = struct.unpack(">H", font[4:6])[0]
    for i in range(num_tables):
        entry_off = 12 + i * 16
        tbl_tag = font[entry_off:entry_off+4]
        if tbl_tag == b'maxp':
            tbl_offset = struct.unpack(">I", font[entry_off+8:entry_off+12])[0]
            # maxPoints at offset +6
            font = font[:tbl_offset+6] + u16(65535) + font[tbl_offset+8:]
            break

    return font

generators = [
    ("font-valid.ttf", gen_valid, "valid baseline"),
    ("font-loca-oob.ttf", gen_loca_oob, "loca points past glyf"),
    ("font-contour-oob.ttf", gen_contour_oob, "wrong contour count"),
    ("font-hmtx-short.ttf", gen_hmtx_short, "maxp.numGlyphs > hmtx entries"),
    ("font-composite-oob.ttf", gen_negative_contours, "composite with MORE_COMPONENTS but no data"),
    ("font-huge-points.ttf", gen_huge_points, "maxPoints=65535"),
]

for fname, gen_func, desc in generators:
    try:
        data = gen_func()
        path = os.path.join(OUT, fname)
        with open(path, "wb") as f:
            f.write(data)
        print(f"OK: {fname} ({len(data)} bytes) — {desc}")
    except Exception as e:
        print(f"ERR: {fname} — {e}")
