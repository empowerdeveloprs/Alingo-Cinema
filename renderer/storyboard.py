import json
import struct
import zlib
from pathlib import Path

PALETTE_BY_BRANCH = {
    "branch_grace": {
        "line_audio": (44, 72, 108),       # نرم نیلا (مکالمہ)
        "micro_pause": (32, 42, 58),      # گہرا خاموش وقفہ
        "response_audio": (78, 118, 104), # پرسکون سبز-نیلا (نرم جواب)
        "tail_pause": (24, 30, 42),       # اختتامی ٹیل
    },
    "branch_bitter": {
        "line_audio": (122, 52, 52),      # سخت سرخ (تلخ جملہ)
        "micro_pause": (48, 22, 26),      # تیز تناؤ والا وقفہ
        "response_audio": (158, 66, 46),  # دفاعی ردِعمل
        "tail_pause": (28, 16, 20),       # اختتامی ٹیل
    },
}

DEFAULT_COLORS = {
    "line_audio": (60, 80, 110),
    "micro_pause": (35, 35, 45),
    "response_audio": (80, 110, 90),
    "tail_pause": (25, 25, 35),
}


def _png_chunk(chunk_type: bytes, data: bytes) -> bytes:
    crc = zlib.crc32(chunk_type + data) & 0xFFFFFFFF
    return struct.pack("!I", len(data)) + chunk_type + data + struct.pack("!I", crc)


def write_solid_png(path: Path, width: int, height: int, rgb: tuple[int, int, int]) -> None:
    r, g, b = rgb
    row = bytes([r, g, b]) * width
    # Filter type 0 (None) per scanline
    raw = b"".join(b"\x00" + row for _ in range(height))
    ihdr = struct.pack("!IIBBBBB", width, height, 8, 2, 0, 0, 0)
    png_bytes = (
        b"\x89PNG\r\n\x1a\n"
        + _png_chunk(b"IHDR", ihdr)
        + _png_chunk(b"IDAT", zlib.compress(raw, level=6))
        + _png_chunk(b"IEND", b"")
    )
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(png_bytes)


def compose_horizontal_strip(tiles: list[tuple[Path, int]], out_path: Path, height: int = 180) -> None:
    """Stitch RGB PNG tiles into one horizontal storyboard strip proportional to duration."""
    canvas_rgb = []
    widths = []
    for tile_path, duration_ms in tiles:
        w = max(40, min(480, int(round(duration_ms / 15))))
        widths.append(w)

    total_w = sum(widths)
    # Decode simple solid-color tiles or fallback to per-segment RGB from manifest
    decoded_rows = []
    for _ in range(height):
        decoded_rows.append(bytearray())

    # Read raw pixel rows via minimal PNG parser only for solid/uniform tiles generated above
    for tile_path, w in zip(tiles, widths):
        p = tile_path[0]
        data = p.read_bytes()
        idat_idx = data.find(b"IDAT")
        length = struct.unpack("!I", data[idat_idx - 4 : idat_idx])[0]
        comp = data[idat_idx + 4 : idat_idx + 4 + length]
        raw = zlib.decompress(comp)
        # First scanline's RGB (after filter byte 0)
        rgb = (raw[1], raw[2], raw[3])
        seg_bytes = bytes(rgb) * w
        for y in range(height):
            decoded_rows[y].extend(seg_bytes)

    raw_out = b"".join(b"\x00" + bytes(row) for row in decoded_rows)
    ihdr = struct.pack("!IIBBBBB", total_w, height, 8, 2, 0, 0, 0)
    png_bytes = (
        b"\x89PNG\r\n\x1a\n"
        + _png_chunk(b"IHDR", ihdr)
        + _png_chunk(b"IDAT", zlib.compress(raw_out, level=6))
        + _png_chunk(b"IEND", b"")
    )
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_bytes(png_bytes)


def render_storyboard(manifest_path: Path, out_dir: Path) -> dict:
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    branch = manifest.get("selected_branch", "branch_grace")
    palette = PALETTE_BY_BRANCH.get(branch, DEFAULT_COLORS)
    segments = manifest.get("segments", [])

    frames_dir = out_dir / "frames"
    frames_dir.mkdir(parents=True, exist_ok=True)

    tiles: list[tuple[Path, int]] = []
    frame_records = []

    for idx, seg in enumerate(segments):
        kind = seg["kind"]
        dur = int(seg["duration_ms"])
        color = palette.get(kind, DEFAULT_COLORS["line_audio"])
        frame_path = frames_dir / f"frame_{idx:02d}_{kind}.png"
        write_solid_png(frame_path, width=320, height=180, rgb=color)
        tiles.append((frame_path, dur))
        frame_records.append({
            "index": idx,
            "kind": kind,
            "start_ms": seg["start_ms"],
            "end_ms": seg["end_ms"],
            "duration_ms": dur,
            "frame": str(frame_path),
        })

    strip_path = out_dir / "storyboard.png"
    compose_horizontal_strip(tiles, strip_path, height=180)

    index_path = out_dir / "storyboard_manifest.json"
    result = {
        "selected_branch": branch,
        "total_duration_ms": manifest.get("total_duration_ms", 0),
        "storyboard_strip": str(strip_path),
        "frames": frame_records,
    }
    index_path.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    return result
