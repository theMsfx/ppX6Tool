"""ppX6Tool - print on the Mafiti Portable Printer X6 (BLE thermal 'cat printer' protocol).

Usage:
  py -3.13 printX6.py "Hello world"
  py -3.13 printX6.py -i photo.png [--no-dither] [--contrast 1.3]
  py -3.13 printX6.py --qr "https://example.com" ["optional caption"] [--qr-ec L|M|Q|H]
  py -3.13 printX6.py -f note.txt --size 32
  py -3.13 printX6.py --project page.json [--no-dither] [--preview out.png]
  echo hi | py -3.13 printX6.py -
Options: --size (font px, default 28), --energy (darkness 1-10, default 3; higher = darker)
         --align left|center|right (text only)
         --font (ttf path), --address (BLE MAC)
"""
import argparse, asyncio, sys
from bleak import BleakClient, BleakScanner
from PIL import Image, ImageDraw, ImageFont

__version__ = "1.1.0"

SERVICE = "0000ae30-0000-1000-8000-00805f9b34fb"
NAME_PREFIX = "X6"  # advertised device name of the printer
CHAR_W = "0000ae01-0000-1000-8000-00805f9b34fb"
CHAR_N = "0000ae02-0000-1000-8000-00805f9b34fb"
WIDTH = 384  # dots (48 bytes per row)


def crc8(d):
    c = 0
    for b in d:
        c ^= b
        for _ in range(8):
            c = ((c << 1) ^ 0x07) & 0xFF if c & 0x80 else (c << 1) & 0xFF
    return c


def pkt(cmd, data=b""):
    return bytes([0x51, 0x78, cmd, 0x00, len(data) & 0xFF, len(data) >> 8]) + data + bytes([crc8(data), 0xFF])


def render(text, size, font_path, align="left"):
    try:
        font = ImageFont.truetype(font_path, size)
    except OSError:
        font = ImageFont.load_default(size)
    probe = ImageDraw.Draw(Image.new("1", (1, 1)))
    lines = []
    for para in text.split("\n"):  # word-wrap to printer width
        cur = ""
        for word in para.split(" "):
            t = (cur + " " + word).strip() if cur else word
            if probe.textlength(t, font=font) <= WIDTH - 8 or not cur:
                cur = t
            else:
                lines.append(cur); cur = word
        lines.append(cur)
    lh = int(size * 1.25)
    img = Image.new("1", (WIDTH, lh * len(lines) + 16), 1)
    d = ImageDraw.Draw(img)
    for i, ln in enumerate(lines):
        w = d.textlength(ln, font=font)
        x = {"left": 4, "center": (WIDTH - w) / 2, "right": WIDTH - 4 - w}[align]
        d.text((max(0, x), 8 + i * lh), ln, font=font, fill=0)
    return img


def load_image(path, dither, contrast):
    from PIL import ImageEnhance, ImageOps
    im = Image.open(path)
    im = ImageOps.exif_transpose(im)
    if im.mode in ("RGBA", "LA", "P"):  # flatten transparency onto white
        im = Image.alpha_composite(Image.new("RGBA", im.size, "white"), im.convert("RGBA"))
    im = im.convert("L")
    im = im.resize((WIDTH, max(1, round(im.height * WIDTH / im.width))), Image.LANCZOS)
    im = ImageOps.autocontrast(im)
    if contrast != 1.0:
        im = ImageEnhance.Contrast(im).enhance(contrast)
    return im.convert("1", dither=Image.FLOYDSTEINBERG if dither else Image.NONE)


def make_qr(data, caption, size, font_path, align, ec):
    import qrcode, qrcode.constants as qc
    levels = {"L": qc.ERROR_CORRECT_L, "M": qc.ERROR_CORRECT_M,
              "Q": qc.ERROR_CORRECT_Q, "H": qc.ERROR_CORRECT_H}
    qr = qrcode.QRCode(error_correction=levels[ec], border=0)
    qr.add_data(data)
    qr.make(fit=True)
    n = len(qr.get_matrix())
    scale = (WIDTH - 32) // n  # whole dots per module keeps edges crisp/scannable
    if scale < 2:
        sys.exit(f"QR data too long for the paper width ({n} modules). Shorten it or lower --qr-ec.")
    qimg = qr.make_image(fill_color="black", back_color="white").convert("1")
    qimg = qimg.resize((n * scale, n * scale), Image.NEAREST)
    parts = [qimg]
    if caption:
        parts.append(render(caption, size, font_path, align))
    h = 16 + qimg.height + sum(p.height for p in parts[1:])
    out = Image.new("1", (WIDTH, h), 1)
    out.paste(qimg, ((WIDTH - qimg.width) // 2, 8))
    if caption:
        out.paste(parts[1], (0, 8 + qimg.height))
    return out


def render_project(path, font_path, dither):
    """Render a ppX6Edit project file (JSON) to a 1-bit image of paper width."""
    import base64, io, json
    with open(path, encoding="utf-8") as fh:
        proj = json.load(fh)
    pw, ph = max(1, int(proj["width"])), max(1, int(proj["height"]))
    S = 2  # supersample, then scale down to the paper width
    im = Image.new("RGB", (pw * S, ph * S), "white")
    d = ImageDraw.Draw(im)

    def rgb(c):  # flatten alpha onto white
        if not c:
            return None
        a = c.get("a", 255) / 255
        return tuple(round(c[k] * a + 255 * (1 - a)) for k in ("r", "g", "b"))

    for o in proj["objects"]:
        b = o["bounds"]
        x0, y0, x1, y1 = (b["min_x"] * S, b["min_y"] * S, b["max_x"] * S, b["max_y"] * S)
        kind = o["object_type"]
        sw = int(round(o.get("stroke_width", 2.0) * S))
        stroke = rgb(o.get("stroke_color")) if sw > 0 else None
        fill = rgb(o.get("rect_fill_color"))
        if kind == "Rectangle":
            r = min(o.get("corner_radius", 0.0) * S, (x1 - x0) / 2, (y1 - y0) / 2)
            d.rounded_rectangle([x0, y0, x1, y1], radius=r, fill=fill, outline=stroke, width=sw if stroke else 0)
        elif kind == "Ellipse":
            d.ellipse([x0, y0, x1, y1], fill=fill, outline=stroke, width=sw if stroke else 0)
        elif kind == "Line":
            pts = [(x0, y1), (x1, y0)] if o.get("flip") else [(x0, y0), (x1, y1)]
            d.line(pts, fill=stroke or (0, 0, 0), width=max(1, sw))
        elif kind == "Image" and o.get("image_data"):
            src = Image.open(io.BytesIO(base64.b64decode(o["image_data"]))).convert("RGBA")
            w, h = max(1, round(x1 - x0)), max(1, round(y1 - y0))
            src = src.resize((w, h), Image.LANCZOS)
            im.paste(src, (round(x0), round(y0)), src)
        elif kind == "Text" and o.get("text_content"):
            size = max(1, round(o.get("text_font_size", 28) * S))
            try:
                font = ImageFont.truetype(font_path, size)
            except OSError:
                font = ImageFont.load_default(size)
            pad = 6 * S
            max_w = max(1, (x1 - x0) - 2 * pad)
            lines = []
            for para in o["text_content"].split("\n"):
                cur = ""
                for word in para.split(" "):
                    t = (cur + " " + word) if cur else word
                    if d.textlength(t, font=font) <= max_w or not cur:
                        cur = t
                    else:
                        lines.append(cur)
                        cur = word
                lines.append(cur)
            asc, desc = font.getmetrics()
            lh = asc + desc
            block = lh * len(lines)
            valign = o.get("text_valign", "Top")
            y = {"Top": y0 + pad, "Middle": (y0 + y1 - block) / 2, "Bottom": y1 - pad - block}[valign]
            halign = o.get("text_align", "Left")
            col = rgb(o.get("text_color")) or (0, 0, 0)
            for i, ln in enumerate(lines):
                w = d.textlength(ln, font=font)
                x = {"Left": x0 + pad, "Center": (x0 + x1 - w) / 2, "Right": x1 - pad - w}[halign]
                d.text((x, y + i * lh), ln, font=font, fill=col)

    im = im.convert("L").resize((WIDTH, max(1, round(ph * WIDTH / pw))), Image.LANCZOS)
    return im.convert("1", dither=Image.FLOYDSTEINBERG if dither else Image.NONE)


def rows(img):
    px = img.load()
    for y in range(img.height):
        row = bytearray(WIDTH // 8)
        for x in range(WIDTH):
            if px[x, y] == 0:  # black dot; LSB = leftmost
                row[x // 8] |= 1 << (x % 8)
        yield bytes(row)


async def find_printer(address=None, timeout=10):
    """Return the BLE device: the given address, else the first X6 printer found by scanning."""
    if address:
        dev = await BleakScanner.find_device_by_address(address, timeout=timeout)
        if not dev:
            sys.exit(f"Printer {address} not found - is it on and in range?")
        return dev
    found = await BleakScanner.discover(timeout=timeout, return_adv=True)
    cands = [d for d, adv in found.values()
             if SERVICE in [u.lower() for u in adv.service_uuids]
             or (d.name or adv.local_name or "").startswith(NAME_PREFIX)]
    if not cands:
        sys.exit("No X6 printer found - switch it on, move closer, or pass --address AA:BB:CC:DD:EE:FF.")
    if len(cands) > 1:
        print("Several printers found, using the first (choose with --address):", file=sys.stderr)
        for d in cands:
            print(f"  {d.address}  {d.name}", file=sys.stderr)
    print(f"Using printer {cands[0].name or '?'} ({cands[0].address})", file=sys.stderr)
    return cands[0]


async def send(c, data, chunk):
    for i in range(0, len(data), chunk):
        await c.write_gatt_char(CHAR_W, data[i:i + chunk], response=False)
        await asyncio.sleep(0.005)


async def main():
    ap = argparse.ArgumentParser(prog="printX6", description="ppX6Tool: print text, images, QR codes and ppX6Edit projects on the Mafiti X6.")
    ap.add_argument("--version", action="version", version=f"ppX6Tool {__version__}")
    ap.add_argument("text", nargs="?", help='text to print, or "-" for stdin')
    ap.add_argument("-f", "--file")
    ap.add_argument("-i", "--image", help="print an image file (PNG/JPG/...) scaled to paper width")
    ap.add_argument("--project", metavar="FILE", help="print a ppX6Edit project file (JSON), page scaled to paper width")
    ap.add_argument("--preview", metavar="PNG", help="render only: save the 1-bit result to PNG and exit (no printing)")
    ap.add_argument("--qr", metavar="DATA", help="print a QR code of DATA (text/URL); positional text becomes a caption")
    ap.add_argument("--qr-ec", choices=["L", "M", "Q", "H"], default="M", help="QR error correction (default M)")
    ap.add_argument("--no-dither", action="store_true", help="plain threshold instead of dithering")
    ap.add_argument("--contrast", type=float, default=1.0)
    ap.add_argument("--size", type=int, default=28)
    ap.add_argument("--energy", type=int, default=3, choices=range(1, 11), metavar="1-10",
                    help="darkness 1 (light) to 10 (darkest), default 3")
    ap.add_argument("--align", choices=["left", "center", "right"], default="left",
                    help="text alignment (default left)")
    ap.add_argument("--font", default="C:/Windows/Fonts/arial.ttf")
    ap.add_argument("--address", metavar="MAC", help="printer BLE address (default: auto-detect by scanning)")
    a = ap.parse_args()
    text = None
    if a.qr:
        caption = a.text if a.text and a.text != "-" else None
        img = make_qr(a.qr, caption, a.size, a.font, "center" if a.align == "left" else a.align, a.qr_ec)
    elif a.project:
        img = render_project(a.project, a.font, not a.no_dither)
    elif a.image:
        img = load_image(a.image, not a.no_dither, a.contrast)
    elif a.file:
        text = open(a.file, encoding="utf-8").read()
    elif a.text == "-":
        text = sys.stdin.read()
    elif a.text:
        text = a.text
    else:
        ap.error("give text, -f FILE, -i IMAGE, or -")
    if text is not None:
        img = render(text.rstrip("\n"), a.size, a.font, a.align)

    if a.preview:
        img.convert("L").save(a.preview)
        print(f"Preview saved to {a.preview} ({img.width}x{img.height} dots).")
        return

    dev = await find_printer(a.address)
    async with BleakClient(dev) as c:
        chunk = max(20, min(c.mtu_size - 3, 180))
        done = asyncio.Event()
        await c.start_notify(CHAR_N, lambda _, d: done.set() if d[2:3] == b"\xa1" else None)
        head = (pkt(0xA4, b"\x33")                       # 200 dpi quality
                + pkt(0xAF, (a.energy * 4000).to_bytes(2, "little"))  # darkness 1-10 -> 4000-40000
                + pkt(0xBD, b"\x20")                     # speed
                + pkt(0xBE, b"\x00" if (a.image or a.qr or a.project) else b"\x01")  # image / text drawing mode
                + pkt(0xA6, bytes.fromhex("aa551738445f5f5f44382c")))  # lattice start
        await send(c, head, chunk)
        for r in rows(img):
            await send(c, pkt(0xA2, r), chunk)
            await asyncio.sleep(0.01)
        tail = (pkt(0xA1, (80).to_bytes(2, "little"))    # feed paper
                + pkt(0xA6, bytes.fromhex("aa5517000000000000000017")))  # lattice end
        await send(c, tail, chunk)
        await asyncio.sleep(2 + img.height / 120)        # let it finish printing
    print(f"Printed {img.height} dot rows.")


if __name__ == "__main__":
    asyncio.run(main())
