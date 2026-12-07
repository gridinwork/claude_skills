"""Fixes the slicing of every plate.  Run after build.py kit (it rebuilds PRINT_KIT, so run this again afterwards).

python slice_report.py slice    sliced project + G-code, time and grams, ПЕЧАТЬ.md of each plate, ПЛАН_ПЕЧАТИ.md, copy of the slicer profiles
python slice_report.py show 02   opens one plate in the slicer window, saves a screenshot, leaves the window open
"""
import ctypes
import glob
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)

import build as B
from tlcad import export as E, project as CFG

KIT = os.path.join(ROOT, "PRINT_KIT")
EXE = r"G:\AI_Soft\3D_printers\tools\orca\orca-slicer.exe"
DATADIR = r"G:\AI_Soft\3D_printers\data\orca_gui"
RESULT = os.path.join(KIT, "результаты_нарезки.json")


def folder(q):
    return os.path.join(KIT, q[7], f"{q[0]}_{q[6]}_{q[1]}")


def project(q):
    return glob.glob(os.path.join(folder(q), "СТОЛ_*.3mf"))[0]


def seconds(t):
    total = 0
    for v, u in re.findall(r"(\d+)\s*([dhms])", t or ""):
        total += int(v) * {"d": 86400, "h": 3600, "m": 60, "s": 1}[u]
    return total


def hhmm(sec):
    return f"{sec // 3600} ч {sec % 3600 // 60:02d} мин"


def slice_all(only=()):
    tmp = tempfile.mkdtemp(prefix="orca_slice_")
    old = json.load(open(RESULT, encoding="utf8")) if os.path.exists(RESULT) else []
    rows = [r for r in old if only and r["num"] not in only]
    for q in B.PLATES:
        if only and q[0] not in only:
            continue
        num, name, mat, spools, rows_, note, printer, cat = q
        d = os.path.join(folder(q), "НАРЕЗКА")
        shutil.rmtree(d, ignore_errors=True)
        os.makedirs(d)
        out3mf = f"СТОЛ_{num}_нарезанный.gcode.3mf"
        r = subprocess.run([EXE, "--datadir", tmp, "--slice", "0", "--outputdir", d, "--export-3mf", out3mf, project(q)], capture_output=True, text=True, errors="replace", timeout=1500, cwd=tmp)
        info = dict(num=num, name=name, printer=printer, cat=cat, mat=mat, code=r.returncode, time=None, sec=0, grams=[], changes=0, support=0, layers=0)
        for g in glob.glob(os.path.join(d, "*.gcode")):
            t = open(g, encoding="utf8", errors="replace").read()
            m = re.search(r"total estimated time: ([^\n;]+)", t)
            w = re.search(r"filament used \[g\] = ([^\n]+)", t)
            info["time"] = m.group(1).strip() if m else None
            info["sec"] = seconds(info["time"])
            info["grams"] = [float(v) for v in w.group(1).split(",")] if w else []
            info["support"] = len(re.findall(r"; ?FEATURE: Support|;TYPE:Support", t))
            info["layers"] = len(re.findall(r"; ?CHANGE_LAYER", t))
            info["changes"] = max(0, len(re.findall(r"M620 S\d", t)) - 3)          # 3 commands belong to the start of any print
        rows.append(info)
        print(num, name, info["code"], info["time"], info["grams"], "support", info["support"], flush=True)
    rows.sort(key=lambda r: r["num"])
    json.dump(rows, open(RESULT, "w", encoding="utf8"), ensure_ascii=False, indent=1)
    shutil.rmtree(tmp, ignore_errors=True)
    write_docs(rows)


def write_docs(rows):
    by = {r["num"]: r for r in rows}
    prof = os.path.join(KIT, "ПРОФИЛИ_СЛАЙСЕРА")
    os.makedirs(prof, exist_ok=True)
    for pr in E.PRINTERS.values():
        for kind, key in (("machine", "machine"), ("process", "process"), ("filament", "PLA"), ("filament", "PETG"), ("filament", "TPU")):
            if key in pr:
                src = os.path.join(E.FLAT, f"{kind}__{pr[key]}.json")
                if os.path.exists(src):
                    shutil.copy(src, os.path.join(prof, os.path.basename(src)))
    total_s = total_g = 0
    L = [f"# План печати {CFG.TITLE}", "", "Слой 0,16 мм, поддержек нет. Заполнение 15 %, у крепежа по его настройкам. Время и граммы взяты из нарезки OrcaSlicer 2.4.2, это оценка слайсера: реальные сравнить на первой печати.", ""]
    cat = None
    for q in B.PLATES:
        r = by[q[0]]
        if q[7] != cat:
            cat = q[7]
            L += [f"## {cat.replace('_', ' ')}", "", "| Стол | Принтер | Катушки | Время | Граммы | Смен цвета | Поддержки |", "|---|---|---|---|---|---|---|"]
        g = sum(r["grams"])
        total_s += r["sec"]
        total_g += g
        coils = ", ".join(B.COLOR_RU.get(c, "") for c in q[3])
        L.append(f"| {q[0]} {q[1].replace('_', ' ').lower()} | {E.PRINTERS[q[6]]['title']} | {coils} | {hhmm(r['sec']) if r['time'] else 'НЕ НАРЕЗАН'} | {g:.0f} | {r['changes']} | {'нет' if not r['support'] else r['support']} |")
        nxt = B.PLATES.index(q) + 1
        if nxt == len(B.PLATES) or B.PLATES[nxt][7] != cat:
            L.append("")
        # plate card
        C = [f"# Стол {q[0]}: {q[1].replace('_', ' ').lower()}", "", f"- Принтер в слайсере: **{E.PRINTERS[q[6]]['machine']}**", f"- Процесс: **{E.PRINTERS[q[6]]['process']}**, слой 0,16 мм, заполнение {B.plate_settings(q[4]).get('sparse_infill_density', '15%')}, поддержки выключены",
             f"- Материал: {q[2]}", f"- Время по нарезке: **{r['time'] or 'НЕ НАРЕЗАН'}**", f"- Всего пластика: **{g:.1f} г**, смен цвета {r['changes']}, слоёв {r['layers']}", "", "| Катушка | Цвет | Граммы |", "|---|---|---|"]
        for i, c in enumerate(q[3]):
            gi = r["grams"][i] if i < len(r["grams"]) else 0
            C.append(f"| {i + 1} | {B.COLOR_RU.get(c, '')} | {gi:.1f} |")
        C += ["", "## Как поменять цвет или пластик", "", f"1. Откройте `{os.path.basename(project(q))}` в Studio Slicer.", "2. В блоке «Материал» нажмите цветной квадрат катушки и выберите новый цвет; для другого пластика выберите другой материал в списке рядом.",
              "3. Нажмите «Нарезать», затем «Распечатать стол». Детали и настройки стола останутся прежними.", "", "Готовая нарезка лежит в папке `НАРЕЗКА`, скриншоты слайсера в `СКРИНШОТЫ`.", ""]
        open(os.path.join(folder(q), "ПЕЧАТЬ.md"), "w", encoding="utf8").write("\n".join(C))
    L = L[:3] + [f"**Итого: {hhmm(total_s)} печати и {total_g:.0f} г пластика.** Столы идут один за другим; на трёх принтерах одновременно выйдет быстрее.", ""] + L[3:]
    L += ["Профили, на которых сделана нарезка, скопированы в `ПРОФИЛИ_СЛАЙСЕРА`. После любой пересборки `build.py kit` запустите `slice_report.py slice`.", ""]
    open(os.path.join(KIT, "ПЛАН_ПЕЧАТИ.md"), "w", encoding="utf8").write("\n".join(L))
    print("ИТОГО", hhmm(total_s), round(total_g), "г")


# ------------------------------------------------------------------ slicer window
u32 = ctypes.windll.user32
EnumProc = ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.c_void_p)


def windows_of(pid):
    found = []
    def cb(h, _):
        p = ctypes.c_ulong()
        u32.GetWindowThreadProcessId(h, ctypes.byref(p))
        if p.value == pid and u32.IsWindowVisible(h):
            b = ctypes.create_unicode_buffer(300)
            u32.GetWindowTextW(h, b, 300)
            if b.value:
                found.append((h, b.value))
        return True
    u32.EnumWindows(EnumProc(cb), 0)
    return found


class Rect(ctypes.Structure):
    _fields_ = [("l", ctypes.c_long), ("t", ctypes.c_long), ("r", ctypes.c_long), ("b", ctypes.c_long)]


def rect(h):
    r = Rect()
    u32.GetWindowRect(h, ctypes.byref(r))
    return r


def click(x, y):
    u32.SetCursorPos(int(x), int(y))
    time.sleep(0.3)
    u32.mouse_event(2, 0, 0, 0, 0)
    u32.mouse_event(4, 0, 0, 0, 0)


def grab(h, path):
    from PIL import ImageGrab
    u32.SetForegroundWindow(h)
    time.sleep(1.0)
    r = rect(h)
    ImageGrab.grab(bbox=(r.l, r.t, r.r, r.b), all_screens=True).save(path)


def show(num):
    """Opens one plate in the slicer window, closes the note about the project format, saves a screenshot and leaves the window open."""
    q = next(x for x in B.PLATES if x[0] == num)
    d = os.path.join(folder(q), "СКРИНШОТЫ")
    os.makedirs(d, exist_ok=True)
    p = subprocess.Popen([EXE, "--datadir", DATADIR, project(q)])
    main, t0 = None, time.time()
    while time.time() - t0 < 60:
        time.sleep(2)
        w = [x for x in windows_of(p.pid) if "OrcaSlicer" in x[1]]
        if w:
            main = w[0][0]
            break
    if not main:
        print(num, "окно не открылось", flush=True)
        return
    u32.ShowWindow(main, 3)
    time.sleep(14)
    for h, title in windows_of(p.pid):
        if h != main and ("Orca" in title or "Bambu" in title):
            u32.SetForegroundWindow(h)
            rr = rect(h)
            click(rr.r - 60, rr.b - 40)
            time.sleep(1)
    time.sleep(10)
    grab(main, os.path.join(d, f"СТОЛ_{num}_на_столе.png"))
    print(num, windows_of(p.pid)[:1], flush=True)


def stamp(path, q):
    """Adds the plate number, time and grams from the slicing result under the screenshot."""
    from PIL import Image, ImageDraw
    r = next(x for x in json.load(open(RESULT, encoding="utf8")) if x["num"] == q[0])
    im = Image.open(path).convert("RGB")
    out = Image.new("RGB", (im.width, im.height + 112), (250, 251, 253))
    out.paste(im, (0, 0))
    d = ImageDraw.Draw(out)
    d.text((24, im.height + 12), f"Стол {q[0]}: {q[1].replace('_', ' ').lower()}. {E.PRINTERS[q[6]]['machine']}, слой 0,16 мм", font=B._font(32, True), fill=(25, 28, 35))
    coils = ", ".join(f"{B.COLOR_RU.get(c, '')} {g:.0f} г" for c, g in zip(q[3], r["grams"]))
    d.text((24, im.height + 60), f"Время по нарезке: {r['time']}. Пластик: {sum(r['grams']):.0f} г ({coils}). Поддержек нет.", font=B._font(28), fill=(25, 28, 35))
    out.save(path)


def shot_sliced(only):
    """Opens the saved sliced project of each plate in the slicer and saves a screenshot of the result, then closes that window."""
    for q in B.PLATES:
        if only and q[0] not in only:
            continue
        d = os.path.join(folder(q), "СКРИНШОТЫ")
        os.makedirs(d, exist_ok=True)
        f = glob.glob(os.path.join(folder(q), "НАРЕЗКА", "*.gcode.3mf"))
        if not f:
            print(q[0], "нет нарезки", flush=True)
            continue
        p = subprocess.Popen([EXE, "--datadir", DATADIR, f[0]])
        main, t0 = None, time.time()
        while time.time() - t0 < 60:
            time.sleep(2)
            w = [x for x in windows_of(p.pid) if "OrcaSlicer" in x[1]]
            if w:
                main = w[0][0]
                break
        if not main:
            print(q[0], "окно не открылось", flush=True)
            p.kill()
            continue
        u32.ShowWindow(main, 3)
        time.sleep(16)
        for h, title in windows_of(p.pid):
            if h != main and ("Orca" in title or "Bambu" in title):
                u32.SetForegroundWindow(h)
                rr = rect(h)
                click(rr.r - 60, rr.b - 40)
                time.sleep(1)
        time.sleep(12)
        path = os.path.join(d, f"СТОЛ_{q[0]}_в_слайсере.png")
        grab(main, path)
        stamp(path, q)
        print(q[0], "снято", flush=True)
        p.kill()
        time.sleep(2)


if __name__ == "__main__":
    what = sys.argv[1] if len(sys.argv) > 1 else "slice"
    if what not in ("slice", "show", "sliced"):
        sys.exit(f"Неизвестная команда: {what}. Можно: slice [столы], sliced [столы], show стол")
    B.init()
    if what == "slice":
        slice_all(sys.argv[2:])
    elif what == "show":
        show(sys.argv[2])
    else:
        shot_sliced(sys.argv[2:])
