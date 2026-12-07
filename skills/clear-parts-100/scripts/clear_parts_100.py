"""Прозрачные детали (фары, фонари, стёкла, маячок) печатаются со 100 % заполнением.

Работает с любым проектом 3MF (OrcaSlicer / Studio Slicer / Bambu Studio):
  находит прозрачные части и ставит им в Metadata/model_settings.config
  sparse_infill_density = 100 % на уровне части (part), а если весь объект прозрачный, то и на уровне объекта.
  Остальные детали не трогаются.

Как находятся прозрачные части (любое условие):
  1) имя части или объекта: lens, фар, фонар, стекл, beacon, маяч, clear, glass, прозрач, transparent, translucent;
  2) катушка (extruder) прозрачная по project_settings.config: в названии пластика есть
     Transparent / Translucent / Clear / прозрач, или цвет с прозрачностью (#RRGGBBAA, AA < FF);
  3) катушки, указанные вручную: --slots 1,4

Запуск:
  python clear_parts_100.py ПРОЕКТ.3mf [ещё.3mf ...] [--slots 1,4] [--inplace] [--check]
    без --inplace пишет рядом новый файл ИМЯ_прозрачные100.3mf;
    с --inplace правит сам файл, а старый кладёт рядом как ИМЯ.до_прозрачных100.3mf;
    --check только показывает, что найдено, ничего не пишет.
Код возврата 2, если прозрачных частей не найдено (чтобы не пропустить ошибку в имени).
"""
import json
import os
import re
import shutil
import sys
import zipfile

NAME_RE = re.compile(r"lens|фар|фонар|стекл|beacon|маяч|clear|glass|прозрач|transparent|translucent", re.I)
FIL_RE = re.compile(r"transparent|translucent|clear|прозрач", re.I)
DENSITY = "100%"
CFG = "Metadata/model_settings.config"


def clear_slots(z):
    """Номера катушек (с 1), которые прозрачные по настройкам проекта."""
    if "Metadata/project_settings.config" not in z.namelist():
        return set()
    try:
        p = json.loads(z.read("Metadata/project_settings.config"))
    except Exception:
        return set()
    out = set()
    names = p.get("filament_settings_id") or []
    cols = p.get("filament_colour") or []
    for i in range(max(len(names), len(cols))):
        n = names[i] if i < len(names) else ""
        c = cols[i] if i < len(cols) else ""
        if FIL_RE.search(n or "") or (len(c) == 9 and c.startswith("#") and c[7:].upper() != "FF"):
            out.add(i + 1)
    return out


def set_meta(block, indent, key, value):
    """Ставит <metadata key=... value=...> в начало блока (заменяет, если уже есть)."""
    pat = re.compile(rf'<metadata key="{key}" value="[^"]*"\s*/>')
    tag = f'<metadata key="{key}" value="{value}"/>'
    if pat.search(block):
        return pat.sub(tag, block, count=1)
    m = re.search(r'<metadata key="name" value="[^"]*"\s*/>', block)
    at = m.end() if m else block.index(">") + 1
    return block[:at] + indent + tag + block[at:]


def patch_config(cfg, slots):
    found = []

    def do_object(om):
        obj = om.group(0)
        oname = (re.search(r'<metadata key="name" value="([^"]*)"', obj) or [None, ""])[1]
        oext = (re.search(r'^\s*<object[^>]*>\s*(?:<metadata[^>]*/>\s*)*?<metadata key="extruder" value="(\d+)"', obj) or [None, "1"])[1]
        parts = list(re.finditer(r"<part\b.*?</part>", obj, re.S))
        hits = []

        def do_part(pm):
            part = pm.group(0)
            pname = (re.search(r'<metadata key="name" value="([^"]*)"', part) or [None, ""])[1]
            ext = (re.search(r'<metadata key="extruder" value="(\d+)"', part) or [None, oext])[1]
            sub = (re.search(r'subtype="([^"]+)"', part) or [None, "normal_part"])[1]
            if sub != "normal_part":
                return part
            why = "имя" if NAME_RE.search(pname) or NAME_RE.search(oname) else "катушка" if int(ext) in slots else None
            if not why:
                return part
            hits.append(pname)
            found.append((oname, pname, int(ext), why))
            ind = re.search(r"\n(\s*)<metadata", part)
            return set_meta(part, "\n" + ind.group(1) if ind else "", "sparse_infill_density", DENSITY)

        new = re.sub(r"<part\b.*?</part>", do_part, obj, flags=re.S)
        normal = [p for p in parts if 'subtype="normal_part"' in p.group(0) or "subtype=" not in p.group(0)]
        if hits and len(hits) == len(normal):            # весь объект прозрачный (например, маячок)
            head_end = new.index("<part") if "<part" in new else len(new)
            ind = re.search(r"\n(\s*)<metadata", new)
            new = set_meta(new[:head_end], "\n" + ind.group(1) if ind else "", "sparse_infill_density", DENSITY) + new[head_end:]
        return new

    return re.sub(r"<object\b.*?</object>", do_object, cfg, flags=re.S), found


def process(path, slots_manual, inplace, check):
    z = zipfile.ZipFile(path)
    slots = clear_slots(z) | slots_manual
    cfg = z.read(CFG).decode("utf8")
    new, found = patch_config(cfg, slots)
    print(f"\n== {os.path.basename(path)}")
    print(f"   прозрачные катушки: {sorted(slots) or 'не определены'}")
    for o, p, e, why in found:
        print(f"   {o} / {p}  (катушка {e}, найдено по: {why}) -> заполнение {DENSITY}")
    if not found:
        print("   ПРОЗРАЧНЫХ ЧАСТЕЙ НЕ НАЙДЕНО. Укажите катушку: --slots N")
        z.close()
        return False
    if check:
        z.close()
        return True
    base, ext = os.path.splitext(path)
    out = path if inplace else base + "_прозрачные100" + ext
    tmp = out + ".tmp"
    with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as w:
        for it in z.infolist():
            data = new.encode("utf8") if it.filename == CFG else z.read(it.filename)
            w.writestr(it, data)
    z.close()
    if inplace:
        shutil.copy2(path, base + ".до_прозрачных100" + ext)
    os.replace(tmp, out)
    print(f"   записано: {out}")
    return True


if __name__ == "__main__":
    args = sys.argv[1:]
    slots, files, inplace, check = set(), [], False, False
    i = 0
    while i < len(args):
        a = args[i]
        if a == "--slots":
            slots = {int(s) for s in args[i + 1].split(",") if s.strip()}
            i += 1
        elif a == "--inplace":
            inplace = True
        elif a == "--check":
            check = True
        else:
            files.append(a)
        i += 1
    if not files:
        print(__doc__)
        sys.exit(1)
    ok = all([process(f, slots, inplace, check) for f in files])
    sys.exit(0 if ok else 2)
