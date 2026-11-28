"""Generate Maaden Steel Works W.L.L. app icon (.png and Windows .ico) using pure Python."""

import os
import struct
import zlib


def _make_png_rgba(size: int = 256) -> bytes:
    """Draw a crisp navy badge with Maaden's angled steel rafters emblem."""
    navy = (15, 59, 112, 255)
    navy_hi = (22, 78, 145, 255)
    white = (255, 255, 255, 255)
    steel = (203, 213, 225, 255)
    amber = (245, 158, 11, 255)
    trans = (0, 0, 0, 0)

    radius = int(size * 0.18)
    rows = []

    def in_rounded_rect(x, y):
        if x < radius and y < radius:
            return (x - radius) ** 2 + (y - radius) ** 2 <= radius ** 2
        if x >= size - radius and y < radius:
            return (x - (size - 1 - radius)) ** 2 + (y - radius) ** 2 <= radius ** 2
        if x < radius and y >= size - radius:
            return (x - radius) ** 2 + (y - (size - 1 - radius)) ** 2 <= radius ** 2
        if x >= size - radius and y >= size - radius:
            return (x - (size - 1 - radius)) ** 2 + (y - (size - 1 - radius)) ** 2 <= radius ** 2
        return True

    # Draw 3 parallel angled steel frames inspired by Maaden's logo
    for y in range(size):
        row = bytearray([0])  # PNG filter type 0
        ny = y / size
        for x in range(size):
            nx = x / size
            if not in_rounded_rect(x, y):
                row.extend(trans)
                continue

            px = navy_hi if ny < 0.48 else navy

            # Accent bar at bottom
            if 0.80 <= ny <= 0.86 and 0.16 <= nx <= 0.84:
                px = amber

            # Three stepped portal frames (left vertical + angled roof rafter)
            # Outer white frame
            if (0.18 <= nx <= 0.24 and 0.28 <= ny <= 0.72) or (
                0.18 <= nx <= 0.62 and abs((ny - 0.30) + 0.34 * (nx - 0.18)) <= 0.028
            ):
                px = white
            # Middle steel frame
            elif (0.31 <= nx <= 0.365 and 0.34 <= ny <= 0.72) or (
                0.31 <= nx <= 0.71 and abs((ny - 0.36) + 0.34 * (nx - 0.31)) <= 0.025
            ):
                px = steel
            # Inner white frame
            elif (0.44 <= nx <= 0.495 and 0.40 <= ny <= 0.72) or (
                0.44 <= nx <= 0.81 and abs((ny - 0.42) + 0.34 * (nx - 0.44)) <= 0.023
            ):
                px = white

            row.extend(px)
        rows.append(bytes(row))

    raw = b"".join(rows)

    def chunk(tag: bytes, data: bytes) -> bytes:
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    ihdr = struct.pack(">IIBBBBB", size, size, 8, 6, 0, 0, 0)
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b"")


def build_ico_from_pngs(png_by_size: list) -> bytes:
    """Wrap PNG images into a valid multi-resolution Windows .ico file."""
    count = len(png_by_size)
    header = struct.pack("<HHH", 0, 1, count)
    offset = 6 + 16 * count
    entries = []
    blobs = []
    for sz, data in png_by_size:
        w = 0 if sz >= 256 else sz
        h = 0 if sz >= 256 else sz
        entries.append(struct.pack("<BBBBHHII", w, h, 0, 0, 1, 32, len(data), offset))
        blobs.append(data)
        offset += len(data)
    return header + b"".join(entries) + b"".join(blobs)


def main():
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    assets_dir = os.path.join(root, "assets")
    os.makedirs(assets_dir, exist_ok=True)

    png_256 = _make_png_rgba(256)
    with open(os.path.join(assets_dir, "maaden_icon.png"), "wb") as fh:
        fh.write(png_256)

    ico_bytes = build_ico_from_pngs(
        [
            (32, _make_png_rgba(32)),
            (48, _make_png_rgba(48)),
            (64, _make_png_rgba(64)),
            (256, png_256),
        ]
    )
    with open(os.path.join(assets_dir, "maaden.ico"), "wb") as fh:
        fh.write(ico_bytes)

    print("Generated assets/maaden_icon.png and assets/maaden.ico")


if __name__ == "__main__":
    main()
