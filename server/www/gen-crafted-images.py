#!/usr/bin/env python3
"""Generate crafted PNG/JPEG files to probe WebKit image decoder bugs on PS5."""

import struct
import zlib
import os

OUT = os.path.dirname(os.path.abspath(__file__))

def crc32(data):
    return struct.pack(">I", zlib.crc32(data) & 0xFFFFFFFF)

def png_chunk(chunk_type, data):
    return struct.pack(">I", len(data)) + chunk_type + data + crc32(chunk_type + data)

PNG_SIG = b'\x89PNG\r\n\x1a\n'

def make_valid_png(w, h, color=(0xFF, 0x00, 0x00, 0xFF)):
    """Make a valid RGBA PNG for reference."""
    ihdr = struct.pack(">IIBBBBB", w, h, 8, 6, 0, 0, 0)  # 8bit RGBA
    # Raw pixel data: filter byte 0 + RGBA per pixel per row
    raw = b''
    for y in range(h):
        raw += b'\x00'  # filter: none
        for x in range(w):
            raw += bytes(color)
    compressed = zlib.compress(raw)
    return PNG_SIG + png_chunk(b'IHDR', ihdr) + png_chunk(b'IDAT', compressed) + png_chunk(b'IEND', b'')

# === 1. PNG with IHDR claiming larger dimensions than actual pixel data ===
def craft_png_oversized_ihdr():
    """IHDR says 256x256 but IDAT only has data for 4x4.
    Decoder might read uninitialized memory for missing rows."""
    ihdr = struct.pack(">IIBBBBB", 256, 256, 8, 6, 0, 0, 0)  # Claims 256x256 RGBA
    # Only provide 4x4 pixel data
    raw = b''
    for y in range(4):
        raw += b'\x00'
        for x in range(4):
            raw += b'\xDE\xAD\xBE\xEF'
    compressed = zlib.compress(raw)
    return PNG_SIG + png_chunk(b'IHDR', ihdr) + png_chunk(b'IDAT', compressed) + png_chunk(b'IEND', b'')

# === 2. PNG with truncated IDAT (zlib stream cut short) ===
def craft_png_truncated_idat():
    """Valid IHDR 64x64, but IDAT zlib stream is truncated mid-way."""
    ihdr = struct.pack(">IIBBBBB", 64, 64, 8, 6, 0, 0, 0)
    raw = b''
    for y in range(64):
        raw += b'\x00'
        for x in range(64):
            raw += b'\xAA\xBB\xCC\xFF'
    compressed = zlib.compress(raw)
    # Truncate to 30% of compressed data
    truncated = compressed[:len(compressed)//3]
    return PNG_SIG + png_chunk(b'IHDR', ihdr) + png_chunk(b'IDAT', truncated) + png_chunk(b'IEND', b'')

# === 3. PNG interlaced (Adam7) with truncated data ===
def craft_png_interlaced_truncated():
    """Interlaced PNG with incomplete pass data."""
    ihdr = struct.pack(">IIBBBBB", 64, 64, 8, 6, 0, 0, 0)
    # Set interlace method to Adam7 (1)
    ihdr = ihdr[:-1] + b'\x01'
    # Provide only partial data (first pass of Adam7)
    # Pass 1: pixels at (0,0), (8,0), (16,0)... every 8th pixel, every 8th row
    pass1_w = (64 + 7) // 8  # 8
    pass1_h = (64 + 7) // 8  # 8
    raw = b''
    for y in range(pass1_h):
        raw += b'\x00'
        for x in range(pass1_w):
            raw += b'\xFF\x00\xFF\xFF'
    compressed = zlib.compress(raw)
    return PNG_SIG + png_chunk(b'IHDR', ihdr) + png_chunk(b'IDAT', compressed) + png_chunk(b'IEND', b'')

# === 4. PNG with negative/huge dimension in IHDR ===
def craft_png_huge_dims():
    """IHDR with very large width (65535) but tiny actual data."""
    ihdr = struct.pack(">IIBBBBB", 65535, 1, 8, 2, 0, 0, 0)  # 65535x1 RGB
    raw = b'\x00' + b'\xFF\x00\x00' * 10  # Only 10 pixels
    compressed = zlib.compress(raw)
    return PNG_SIG + png_chunk(b'IHDR', ihdr) + png_chunk(b'IDAT', compressed) + png_chunk(b'IEND', b'')

# === 5. PNG with multiple IDAT chunks, second one has wrong data ===
def craft_png_multi_idat():
    """Split IDAT into multiple chunks with crafted boundaries."""
    ihdr = struct.pack(">IIBBBBB", 32, 32, 8, 6, 0, 0, 0)
    raw = b''
    for y in range(32):
        raw += b'\x00'
        for x in range(32):
            raw += bytes([x*8, y*8, 128, 255])
    compressed = zlib.compress(raw)
    # Split into 3 chunks
    c1 = compressed[:len(compressed)//3]
    c2 = compressed[len(compressed)//3:2*len(compressed)//3]
    c3 = compressed[2*len(compressed)//3:]
    return (PNG_SIG + png_chunk(b'IHDR', ihdr) +
            png_chunk(b'IDAT', c1) +
            png_chunk(b'IDAT', c2) +
            png_chunk(b'IDAT', c3) +
            png_chunk(b'IEND', b''))

# === 6. PNG with wrong CRC (might bypass validation) ===
def craft_png_bad_crc():
    """Valid PNG but IHDR chunk has wrong CRC."""
    ihdr_data = struct.pack(">IIBBBBB", 64, 64, 8, 6, 0, 0, 0)
    # Manually build IHDR chunk with bad CRC
    bad_ihdr = struct.pack(">I", len(ihdr_data)) + b'IHDR' + ihdr_data + b'\xDE\xAD\xBE\xEF'
    raw = b''
    for y in range(64):
        raw += b'\x00' + b'\xDD\xDD\xDD\xFF' * 64
    compressed = zlib.compress(raw)
    return PNG_SIG + bad_ihdr + png_chunk(b'IDAT', compressed) + png_chunk(b'IEND', b'')

# === 7. PNG with ancillary chunks containing crafted data ===
def craft_png_crafted_text():
    """PNG with tEXt chunks containing very long strings (buffer overflow probe)."""
    ihdr = struct.pack(">IIBBBBB", 8, 8, 8, 2, 0, 0, 0)
    raw = b''
    for y in range(8):
        raw += b'\x00' + b'\xFF\x00\x00' * 8
    compressed = zlib.compress(raw)

    # Very long tEXt chunk
    long_text = b'Comment\x00' + b'A' * 100000
    # iTXt with crafted encoding
    itxt = b'Comment\x00\x00\x00\x00\x00' + b'B' * 50000

    return (PNG_SIG + png_chunk(b'IHDR', ihdr) +
            png_chunk(b'tEXt', long_text) +
            png_chunk(b'iTXt', itxt) +
            png_chunk(b'IDAT', compressed) +
            png_chunk(b'IEND', b''))

# === 8. PNG with sRGB + iCCP conflict ===
def craft_png_profile_conflict():
    """PNG with both sRGB and iCCP chunks (spec violation, parser confusion)."""
    ihdr = struct.pack(">IIBBBBB", 16, 16, 8, 6, 0, 0, 0)
    raw = b''
    for y in range(16):
        raw += b'\x00' + b'\xCC\xCC\xCC\xFF' * 16
    compressed = zlib.compress(raw)

    srgb = b'\x00'  # rendering intent: perceptual
    # Fake iCCP with crafted profile
    fake_profile = zlib.compress(b'\x00' * 128 + b'\xFF' * 128)
    iccp = b'fake\x00\x00' + fake_profile

    return (PNG_SIG + png_chunk(b'IHDR', ihdr) +
            png_chunk(b'sRGB', srgb) +
            png_chunk(b'iCCP', iccp) +
            png_chunk(b'IDAT', compressed) +
            png_chunk(b'IEND', b''))

# === 9. Minimal valid JPEG with crafted DQT ===
def craft_jpeg_bad_dqt():
    """JPEG with malformed quantization table."""
    # Minimal JPEG structure
    data = b'\xFF\xD8'  # SOI
    # APP0 JFIF
    app0 = b'JFIF\x00\x01\x01\x00\x00\x01\x00\x01\x00\x00'
    data += b'\xFF\xE0' + struct.pack(">H", len(app0)+2) + app0
    # DQT with wrong length (claims 65 bytes but only has 10)
    dqt = b'\x00' + b'\x08' * 10  # table 0, only 10 values instead of 64
    data += b'\xFF\xDB' + struct.pack(">H", len(dqt)+2) + dqt
    # SOF0
    sof = struct.pack(">BHHB", 8, 8, 8, 1) + b'\x01\x11\x00'  # 8x8, 1 component
    data += b'\xFF\xC0' + struct.pack(">H", len(sof)+2) + sof
    # DHT
    dht = b'\x00' + b'\x00'*16 + b''  # empty huffman table
    data += b'\xFF\xC4' + struct.pack(">H", len(dht)+2) + dht
    # SOS
    sos = b'\x01\x01\x00\x00\x3F\x00'
    data += b'\xFF\xDA' + struct.pack(">H", len(sos)+2) + sos
    # Scan data (garbage)
    data += b'\xAA' * 64
    data += b'\xFF\xD9'  # EOI
    return data

# === 10. JPEG with huge dimensions in SOF ===
def craft_jpeg_huge_dims():
    """JPEG SOF claiming 65535x65535 but minimal scan data."""
    data = b'\xFF\xD8'
    app0 = b'JFIF\x00\x01\x01\x00\x00\x01\x00\x01\x00\x00'
    data += b'\xFF\xE0' + struct.pack(">H", len(app0)+2) + app0
    # DQT
    dqt = b'\x00' + bytes(range(1, 65))
    data += b'\xFF\xDB' + struct.pack(">H", len(dqt)+2) + dqt
    # SOF0 with 65535x65535
    sof = struct.pack(">BHHB", 8, 65535, 65535, 1) + b'\x01\x11\x00'
    data += b'\xFF\xC0' + struct.pack(">H", len(sof)+2) + sof
    # Minimal DHT
    dht = b'\x00' + b'\x01' + b'\x00'*15 + b'\x00'  # 1 code of length 1
    data += b'\xFF\xC4' + struct.pack(">H", len(dht)+2) + dht
    # SOS
    sos = b'\x01\x01\x00\x00\x3F\x00'
    data += b'\xFF\xDA' + struct.pack(">H", len(sos)+2) + sos
    data += b'\x00' * 100
    data += b'\xFF\xD9'
    return data

# === Generate all files ===
os.makedirs(os.path.join(OUT, "crafted"), exist_ok=True)

files = {
    "valid.png": make_valid_png(64, 64),
    "oversized-ihdr.png": craft_png_oversized_ihdr(),
    "truncated-idat.png": craft_png_truncated_idat(),
    "interlaced-trunc.png": craft_png_interlaced_truncated(),
    "huge-dims.png": craft_png_huge_dims(),
    "multi-idat.png": craft_png_multi_idat(),
    "bad-crc.png": craft_png_bad_crc(),
    "long-text.png": craft_png_crafted_text(),
    "profile-conflict.png": craft_png_profile_conflict(),
    "bad-dqt.jpg": craft_jpeg_bad_dqt(),
    "huge-dims.jpg": craft_jpeg_huge_dims(),
}

for name, data in files.items():
    path = os.path.join(OUT, "crafted", name)
    with open(path, "wb") as f:
        f.write(data)
    print(f"  {name}: {len(data)} bytes")

print(f"\nGenerated {len(files)} files in {os.path.join(OUT, 'crafted')}/")
