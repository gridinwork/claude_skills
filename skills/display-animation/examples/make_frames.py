"""Test animation frames for the FUEL WALL display test (SD card).

Writes raw RGB565 little-endian frames (what draw16bitRGBBitmap expects on ESP32):
  sd_card/anim/spr_000.raw ...  160x160  — line shaker icon, gold powder filling (24 frames)
  sd_card/anim/full_000.raw ... W x H    — full-screen "Press to dispense" scene with a moving glow (12 frames)
plus preview PNG/GIF in sd_card/preview/ (not needed on the card).

Usage:  py -I -X utf8 tools/make_frames.py [--w 240 --h 320]
Copy the folder sd_card/anim to the root of a FAT32 microSD card (/anim/...).
"""
import argparse, math, os
from PIL import Image, ImageDraw, ImageFilter, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(os.path.dirname(HERE), "sd_card")
GOLD = (212, 175, 55)
GREEN = (46, 204, 113)
WHITE = (240, 240, 240)


def to_rgb565_le(img: Image.Image) -> bytes:
    px = img.convert("RGB").tobytes()
    out = bytearray(len(px) // 3 * 2)
    j = 0
    for i in range(0, len(px), 3):
        r, g, b = px[i], px[i + 1], px[i + 2]
        v = ((r & 0xF8) << 8) | ((g & 0xFC) << 3) | (b >> 3)
        out[j] = v & 0xFF
        out[j + 1] = v >> 8
        j += 2
    return bytes(out)


def font(size):
    for f in ("C:/Windows/Fonts/arialbd.ttf", "C:/Windows/Fonts/arial.ttf"):
        if os.path.exists(f):
            return ImageFont.truetype(f, size)
    return ImageFont.load_default()


def shaker(d: ImageDraw.ImageDraw, cx, top, w, h, fill_frac, t):
    """Line-art shaker: lid + tapered body; powder level fill_frac 0..1 with a few falling grains."""
    bw_top, bw_bot = w, int(w * 0.78)
    body = [(cx - bw_top // 2, top + 16), (cx + bw_top // 2, top + 16),
            (cx + bw_bot // 2, top + h), (cx - bw_bot // 2, top + h)]
    # powder (filled polygon clipped to body by interpolation)
    lvl = top + h - int((h - 20) * fill_frac)
    if fill_frac > 0:
        def half(y):
            k = (y - (top + 16)) / (h - 16)
            return (bw_top + (bw_bot - bw_top) * k) / 2 - 3
        poly = [(cx - half(lvl), lvl), (cx + half(lvl), lvl), (cx + half(top + h - 3), top + h - 3), (cx - half(top + h - 3), top + h - 3)]
        d.polygon(poly, fill=(150, 118, 40))
        d.line([(cx - half(lvl), lvl), (cx + half(lvl), lvl)], fill=GOLD, width=2)
    d.line(body + [body[0]], fill=WHITE, width=3, joint="curve")
    d.rounded_rectangle([cx - bw_top // 2 - 4, top, cx + bw_top // 2 + 4, top + 14], radius=4, outline=WHITE, width=3)
    # falling grains
    for k in range(7):
        ph = (t * 0.9 + k / 7.0) % 1.0
        y = top - 40 + ph * (lvl - top + 30)
        x = cx + math.sin(k * 2.1 + t * 3) * 10
        d.ellipse([x - 2, y - 2, x + 2, y + 2], fill=GOLD)


def sprite_frames(n=24, size=160):
    frames = []
    for i in range(n):
        t = i / n
        im = Image.new("RGB", (size, size), (0, 0, 0))
        d = ImageDraw.Draw(im)
        shaker(d, size // 2, 46, 70, 100, fill_frac=0.15 + 0.7 * t, t=t)
        frames.append(im)
    return frames


def full_frames(W, H, n=12):
    frames = []
    f1, f2 = font(max(14, W // 12)), font(max(10, W // 20))
    for i in range(n):
        t = i / n
        im = Image.new("RGB", (W, H), (0, 0, 0))
        glow = Image.new("RGB", (W, H), (0, 0, 0))
        g = ImageDraw.Draw(glow)
        r = int(W * 0.32 + W * 0.03 * math.sin(2 * math.pi * t))
        cy = int(H * 0.42)
        g.ellipse([W // 2 - r, cy - r, W // 2 + r, cy + r], outline=GREEN, width=10)
        glow = glow.filter(ImageFilter.GaussianBlur(8))
        im.paste(glow)
        d = ImageDraw.Draw(im)
        d.ellipse([W // 2 - r, cy - r, W // 2 + r, cy + r], outline=GREEN, width=3)
        shaker(d, W // 2, cy - int(W * 0.18), int(W * 0.22), int(W * 0.32), fill_frac=0.0, t=t)
        for txt, f, y, c in (("PRESS TO DISPENSE", f1, int(H * 0.76), WHITE), ("1 serving  30g", f2, int(H * 0.84), GOLD)):
            tw = d.textlength(txt, font=f)
            d.text(((W - tw) / 2, y), txt, font=f, fill=c)
        frames.append(im)
    return frames


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--w", type=int, default=240)
    ap.add_argument("--h", type=int, default=320)
    ap.add_argument("--out", default=OUT)
    a = ap.parse_args()
    adir, pdir = os.path.join(a.out, "anim"), os.path.join(a.out, "preview")
    os.makedirs(adir, exist_ok=True); os.makedirs(pdir, exist_ok=True)
    for f in os.listdir(adir):
        os.remove(os.path.join(adir, f))
    spr = sprite_frames()
    full = full_frames(a.w, a.h)
    for k, im in enumerate(spr):
        open(os.path.join(adir, f"spr_{k:03d}.raw"), "wb").write(to_rgb565_le(im))
    for k, im in enumerate(full):
        open(os.path.join(adir, f"full_{k:03d}.raw"), "wb").write(to_rgb565_le(im))
    spr[0].save(os.path.join(pdir, "sprite.gif"), save_all=True, append_images=spr[1:], duration=60, loop=0)
    full[0].save(os.path.join(pdir, "full.gif"), save_all=True, append_images=full[1:], duration=80, loop=0)
    sheet = Image.new("RGB", (a.w + 20 + 160 * 2, max(a.h, 330)), (30, 30, 30))
    sheet.paste(full[0], (0, 0)); sheet.paste(spr[0], (a.w + 10, 0)); sheet.paste(spr[len(spr) * 2 // 3], (a.w + 10, 170))
    sheet.save(os.path.join(pdir, "preview.png"))
    print(f"sprites {len(spr)} x {160*160*2} B, full {len(full)} x {a.w*a.h*2} B -> {adir}")


if __name__ == "__main__":
    main()
