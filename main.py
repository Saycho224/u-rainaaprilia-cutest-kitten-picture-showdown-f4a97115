#!/usr/bin/env python3
"""The Watering Can Nap — make.fun entry program.

Copies the bundled entry.png to $MAKEFUN_OUTPUT_DIR/entry.png
(default /output/entry.png), validating it against the competition
gate first: a whole PNG or JPEG, at most 1 MiB (1,048,576 bytes) and
at most 1024 by 1024 pixels. The written file is then verified
byte-for-byte (size + SHA-256) against the source; any mismatch or
gate failure exits non-zero with a loud error.

Python 3 standard library only. No network access.
"""

import hashlib
import os
import shutil
import struct
import sys

MAX_BYTES = 1_048_576
MAX_DIM = 1024
SOURCE_NAME = "entry.png"
DEST_NAME = "entry.png"


def fail(message):
    print(f"ERROR: {message}", file=sys.stderr)
    sys.exit(1)


def read_png_dimensions(data):
    """Return (width, height) from a PNG IHDR chunk, or None.

    Also verifies the IHDR chunk's CRC-32, so a truncated or
    corrupted header is rejected instead of trusted.
    """
    if len(data) < 33:
        return None
    if data[:8] != b"\x89PNG\r\n\x1a\n":
        return None
    if data[12:16] != b"IHDR":
        return None
    import zlib
    stored_crc = struct.unpack(">I", data[29:33])[0]
    actual_crc = zlib.crc32(data[12:29]) & 0xFFFFFFFF
    if stored_crc != actual_crc:
        return None
    width, height = struct.unpack(">II", data[16:24])
    return width, height


def read_jpeg_dimensions(data):
    """Return (width, height) from a JPEG SOF marker, or None."""
    if len(data) < 4 or data[0] != 0xFF or data[1] != 0xD8:
        return None
    pos = 2
    while pos + 9 < len(data):
        if data[pos] != 0xFF:
            return None
        marker = data[pos + 1]
        if marker in (0xD8, 0xD9) or 0xD0 <= marker <= 0xD7:
            pos += 2
            continue
        if pos + 4 > len(data):
            return None
        seg_len = struct.unpack(">H", data[pos + 2:pos + 4])[0]
        if seg_len < 2 or pos + 2 + seg_len > len(data):
            return None
        # SOF0-SOF3, SOF5-SOF7, SOF9-SOF11, SOF13-SOF15 carry dimensions.
        if marker in (0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7,
                      0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF):
            height, width = struct.unpack(">HH", data[pos + 5:pos + 9])
            return width, height
        pos += 2 + seg_len
    return None


def validate_image(data, path):
    """Check format, size and dimensions against the gate."""
    if len(data) > MAX_BYTES:
        fail(f"{path}: {len(data)} bytes exceeds the 1 MiB gate "
             f"({MAX_BYTES} bytes)")
    dims = read_png_dimensions(data)
    kind = "PNG"
    if dims is None:
        dims = read_jpeg_dimensions(data)
        kind = "JPEG"
    if dims is None:
        fail(f"{path}: not a whole PNG or JPEG image")
    width, height = dims
    if width > MAX_DIM or height > MAX_DIM:
        fail(f"{path}: {width}x{height} exceeds the {MAX_DIM}x{MAX_DIM} "
             f"gate")
    if width == 0 or height == 0:
        fail(f"{path}: zero dimension ({width}x{height})")
    return kind, width, height


def main():
    here = os.path.dirname(os.path.abspath(__file__))
    source = os.path.join(here, SOURCE_NAME)
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    dest = os.path.join(out_dir, DEST_NAME)

    if not os.path.isfile(source):
        fail(f"source image missing: {source}")

    with open(source, "rb") as fh:
        data = fh.read()

    kind, width, height = validate_image(data, source)
    source_sha = hashlib.sha256(data).hexdigest()
    print(f"source: {source} ({kind} {width}x{height}, "
          f"{len(data)} bytes, sha256 {source_sha})")

    os.makedirs(out_dir, exist_ok=True)
    shutil.copyfile(source, dest)

    with open(dest, "rb") as fh:
        written = fh.read()
    written_sha = hashlib.sha256(written).hexdigest()
    if len(written) != len(data):
        fail(f"size mismatch after copy: wrote {len(written)} bytes, "
             f"expected {len(data)}")
    if written_sha != source_sha:
        fail(f"sha256 mismatch after copy: wrote {written_sha}, "
             f"expected {source_sha}")

    print(f"wrote: {dest} ({len(written)} bytes, sha256 {written_sha})")
    print("gate: PASS — entry.png is valid")
    return 0


if __name__ == "__main__":
    sys.exit(main())
