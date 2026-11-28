"""Kartenbild einer Sitzung für Discord: der Weg auf der Zonenkarte, auf der du am meisten unterwegs warst.

Ohne Bildbibliothek: PNG lesen und schreiben (zlib, die fünf PNG-Filter) und einfache Linien und Punkte zeichnen –
die .exe bringt kein Pillow mit. Die Zonenkarte kommt als PNG aus dem Bildordner (von Wowhead, wie auf der Karte);
fehlt sie, zeichnet Leeroyzan den Weg auf ein Raster.
"""
from __future__ import annotations

import struct
import zlib
from pathlib import Path

from .mapdata import parse_route

OUT_SIZE = (800, 533)
PNG_SIG = b"\x89PNG\r\n\x1a\n"
ROUTE = (230, 187, 112)
FLIGHT = (79, 195, 217)
GHOST = (154, 163, 161)
OUTLINE = (16, 22, 21)
PIN_COLORS = {"death": (224, 82, 74), "level": (255, 213, 74), "boss": (199, 125, 255), "loot": (74, 156, 255),
              "rare": (200, 204, 202)}


class PngError(ValueError):
    pass


# ----- PNG ------------------------------------------------------------------------------- #
def decode_png(data: bytes) -> tuple[int, int, bytearray]:
    """PNG (8 Bit, nicht verschachtelt: Grau, RGB, Palette, Grau+Alpha, RGBA) -> (Breite, Höhe, RGB-Bytes)."""
    if not data.startswith(PNG_SIG):
        raise PngError("no png")
    pos, idat, plte = 8, [], b""
    w = h = depth = ctype = inter = 0
    while pos + 8 <= len(data):
        n, kind = struct.unpack(">I4s", data[pos:pos + 8])
        body = data[pos + 8:pos + 8 + n]
        pos += 12 + n
        if kind == b"IHDR":
            w, h, depth, ctype, _, _, inter = struct.unpack(">IIBBBBB", body)
        elif kind == b"PLTE":
            plte = body
        elif kind == b"IDAT":
            idat.append(body)
        elif kind == b"IEND":
            break
    if depth != 8 or inter or ctype not in (0, 2, 3, 4, 6) or not w or not h:
        raise PngError(f"unsupported png ({depth} bit, type {ctype}, interlace {inter})")
    bpp = {0: 1, 2: 3, 3: 1, 4: 2, 6: 4}[ctype]
    raw = zlib.decompress(b"".join(idat))
    stride = w * bpp
    out = bytearray(stride * h)
    prev = bytearray(stride)
    p = 0
    for y in range(h):
        f = raw[p]
        line = bytearray(raw[p + 1:p + 1 + stride])
        p += 1 + stride
        if f == 1:
            for i in range(bpp, stride):
                line[i] = (line[i] + line[i - bpp]) & 255
        elif f == 2:
            line = bytearray((a + b) & 255 for a, b in zip(line, prev))
        elif f == 3:
            for i in range(stride):
                left = line[i - bpp] if i >= bpp else 0
                line[i] = (line[i] + ((left + prev[i]) >> 1)) & 255
        elif f == 4:
            for i in range(stride):
                a = line[i - bpp] if i >= bpp else 0
                b = prev[i]
                c = prev[i - bpp] if i >= bpp else 0
                pa, pb, pc = abs(b - c), abs(a - c), abs(a + b - 2 * c)
                line[i] = (line[i] + (a if pa <= pb and pa <= pc else (b if pb <= pc else c))) & 255
        elif f != 0:
            raise PngError(f"bad filter {f}")
        out[y * stride:(y + 1) * stride] = line
        prev = line
    if ctype == 2:
        return w, h, out
    rgb = bytearray(w * h * 3)
    if ctype == 6:
        rgb[0::3], rgb[1::3], rgb[2::3] = out[0::4], out[1::4], out[2::4]
    elif ctype == 4:
        rgb[0::3] = rgb[1::3] = rgb[2::3] = out[0::2]
    elif ctype == 0:
        rgb[0::3] = rgb[1::3] = rgb[2::3] = out
    else:
        if len(plte) < 3:
            raise PngError("palette missing")
        for i, v in enumerate(out):
            rgb[i * 3:i * 3 + 3] = plte[v * 3:v * 3 + 3] or b"\0\0\0"
    return w, h, rgb


def encode_png(w: int, h: int, rgb: bytes | bytearray) -> bytes:
    stride = w * 3
    raw = b"".join(b"\0" + bytes(rgb[y * stride:(y + 1) * stride]) for y in range(h))

    def chunk(kind: bytes, body: bytes) -> bytes:
        return struct.pack(">I", len(body)) + kind + body + struct.pack(">I", zlib.crc32(kind + body) & 0xFFFFFFFF)
    return (PNG_SIG + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(raw, 6)) + chunk(b"IEND", b""))


def scale_nearest(w: int, h: int, rgb: bytearray, nw: int, nh: int) -> bytearray:
    out = bytearray(nw * nh * 3)
    xs = [min(w - 1, x * w // nw) * 3 for x in range(nw)]
    for y in range(nh):
        sy = min(h - 1, y * h // nh) * w * 3
        row = bytearray()
        for sx in xs:
            row += rgb[sy + sx:sy + sx + 3]
        out[y * nw * 3:(y + 1) * nw * 3] = row
    return out


# ----- Zeichnen -------------------------------------------------------------------------- #
class Canvas:
    def __init__(self, w: int, h: int, rgb: bytearray | None = None, bg=(24, 32, 28)):
        self.w, self.h = w, h
        self.px = rgb if rgb is not None else bytearray(bytes(bg) * (w * h))

    def dot(self, x: float, y: float, r: float, color) -> None:
        ri = int(r + 1)
        cx, cy = int(round(x)), int(round(y))
        c = bytes(color)
        for dy in range(-ri, ri + 1):
            yy = cy + dy
            if not 0 <= yy < self.h:
                continue
            span = int((max(0.0, r * r - dy * dy)) ** 0.5)
            x0, x1 = max(0, cx - span), min(self.w - 1, cx + span)
            if x1 >= x0:
                i = (yy * self.w + x0) * 3
                self.px[i:i + (x1 - x0 + 1) * 3] = c * (x1 - x0 + 1)

    def line(self, x0: float, y0: float, x1: float, y1: float, color, width: float = 2, dash: int = 0) -> None:
        d = max(abs(x1 - x0), abs(y1 - y0))
        steps = max(1, int(d))
        r = width / 2
        for i in range(steps + 1):
            if dash and (i // dash) % 2:
                continue
            t = i / steps
            self.dot(x0 + (x1 - x0) * t, y0 + (y1 - y0) * t, r, color)

    def darken(self, f: float = 0.8) -> None:
        self.px = bytearray(int(v * f) for v in self.px)

    def grid(self, color=(36, 48, 42)) -> None:
        for i in range(1, 10):
            gx, gy = self.w * i / 10, self.h * i / 10
            self.line(gx, 0, gx, self.h - 1, color, 1)
            self.line(0, gy, self.w - 1, gy, color, 1)

    def png(self) -> bytes:
        return encode_png(self.w, self.h, self.px)


# ----- Kartenbild einer Sitzung ---------------------------------------------------------- #
def best_zone(s: dict) -> int:
    """Die Karte mit den meisten Wegpunkten dieser Sitzung (0 = kein Weg aufgezeichnet)."""
    count: dict[int, int] = {}
    for sg in (s.get("map") or {}).get("segs") or []:
        count[sg["m"]] = count.get(sg["m"], 0) + sg.get("d", "").count(";") + 1
    return max(count, key=count.get) if count else 0


def draw_route(s: dict, ui: int, background: tuple[int, int, bytearray] | None = None, size: tuple[int, int] = OUT_SIZE) -> bytes:
    w, h = size
    if background:
        bw, bh, rgb = background
        cv = Canvas(w, h, rgb if (bw, bh) == (w, h) else scale_nearest(bw, bh, rgb, w, h))
        cv.darken(0.85)
    else:
        cv = Canvas(w, h)
        cv.grid()
    sx, sy = w / 100, h / 100
    M = s.get("map") or {}
    first = last = None
    for sg in M.get("segs") or []:
        if sg["m"] != ui:
            continue
        pts = [(x * sx, y * sy) for x, y, _ in parse_route(sg.get("d", ""), sg.get("t", 0))]
        if not pts:
            continue
        first = first or pts[0]
        last = pts[-1]
        color, dash = {"t": (FLIGHT, 6), "g": (GHOST, 3)}.get(sg.get("k", ""), (ROUTE, 0))
        for a, b in zip(pts, pts[1:]):
            cv.line(a[0], a[1], b[0], b[1], OUTLINE, 5, dash)
        for a, b in zip(pts, pts[1:]):
            cv.line(a[0], a[1], b[0], b[1], color, 3, dash)
        if len(pts) == 1:
            cv.dot(pts[0][0], pts[0][1], 3, color)
    for p in M.get("pins") or []:
        color = PIN_COLORS.get(p.get("k"))
        if color and p.get("m") == ui and p.get("x") is not None:
            cv.dot(p["x"] * sx, p["y"] * sy, 6, OUTLINE)
            cv.dot(p["x"] * sx, p["y"] * sy, 4, color)
    if first:
        cv.dot(first[0], first[1], 7, OUTLINE)
        cv.dot(first[0], first[1], 5, (64, 192, 64))
    if last:
        cv.dot(last[0], last[1], 8, OUTLINE)
        cv.dot(last[0], last[1], 6, (255, 209, 0))
    return cv.png()


def route_image(s: dict, flavor: str, area_of, size: tuple[int, int] = OUT_SIZE) -> tuple[bytes, int] | None:
    """PNG mit dem Weg einer Sitzung und die gezeigte Karte – None ohne aufgezeichneten Weg.
    area_of(UiMapID) liefert die Gebiets-ID fürs Kartenbild (0 = keins)."""
    ui = best_zone(s)
    if not ui:
        return None
    bg = None
    area = area_of(ui) if area_of else 0
    if area:
        try:
            from .mapdata import map_image, scaled_map_image
            path, url = map_image(flavor, area)
            if path:
                small = scaled_map_image(url, size) if url else None
                bg = decode_png(Path(small or path).read_bytes())
        except (OSError, PngError, zlib.error, ValueError, struct.error):
            bg = None
    return draw_route(s, ui, bg, size), ui


def with_image(msg: dict, name: str = "route.png") -> dict:
    """Die Nachricht mit dem Bild im ersten Embed (der Anhang kommt per multipart dazu)."""
    out = dict(msg)
    embeds = [dict(e) for e in (msg.get("embeds") or [])]
    if embeds and "image" not in embeds[0]:
        embeds[0]["image"] = {"url": f"attachment://{name}"}
        out["embeds"] = embeds
    return out
