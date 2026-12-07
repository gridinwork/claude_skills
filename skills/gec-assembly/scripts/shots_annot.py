"""Подписи на рендере: python shots_annot.py out.png "Имя=текст|цвет;..." [заголовок]"""
import sys, json
from PIL import Image, ImageDraw, ImageFont
png = sys.argv[1]; pts = json.load(open(png + ".json", encoding="utf-8"))
spec = [s.split("=") for s in sys.argv[2].split(";") if s]
title = sys.argv[3] if len(sys.argv) > 3 else ""
im = Image.open(png).convert("RGB"); W, H = im.size; dr = ImageDraw.Draw(im)
f = ImageFont.truetype("C:/Windows/Fonts/arialbd.ttf", 26); ft = ImageFont.truetype("C:/Windows/Fonts/arialbd.ttf", 34)
# подписи по краям: левая и правая колонки
left = [(n, t) for n, t in spec if n in pts and pts[n][0] < W / 2]; right = [(n, t) for n, t in spec if n in pts and pts[n][0] >= W / 2]
def col(t, y0, items, side):
    for i, (n, t) in enumerate(sorted(items, key=lambda a: pts[a[0]][1])):
        txt, _, color = t.partition("|"); color = color or "#c00000"
        y = y0 + i * 52; x = 20 if side == 0 else W - 20
        w = dr.textlength(txt, font=f)
        bx = x if side == 0 else x - w
        dr.rectangle([bx - 6, y - 4, bx + w + 6, y + 34], fill="white", outline=color, width=3)
        dr.text((bx, y), txt, fill=color, font=f)
        ax = bx + w + 6 if side == 0 else bx - 6
        px, py = pts[n]; dr.line([ax, y + 15, px, py], fill=color, width=3); dr.ellipse([px - 7, py - 7, px + 7, py + 7], outline=color, width=4)
col(None, 70, left, 0); col(None, 70, right, 1)
if title: dr.rectangle([0, 0, W, 54], fill="#202020"); dr.text((14, 8), title, fill="white", font=ft)
im.save(png)
