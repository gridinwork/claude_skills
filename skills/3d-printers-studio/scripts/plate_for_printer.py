"""Подготовить детали (STL) к печати на конкретном принтере студии: проверить, что влезают, разложить по столам
(несколько столов, если на один не помещается), нарезать нашим OrcaSlicer с профилями студии и выгрузить проекты.
Печать НЕ запускает и на принтер ничего не отправляет — это делает Олег (или send_bambu.py / send_moonraker.py с его «да»).

  python scripts/plate_for_printer.py --printer a1mini --out data/out/заказ_15 a.stl b.stl c.stl
  python scripts/plate_for_printer.py --printer a2l --material PETG --part-filament корпус.stl=1 --part-filament текст.stl=2 \
         --filaments PETG,PLA,PLA,PETG --out data/out/рамка a.stl корпус.stl текст.stl
  --nozzle 0.2|0.4|0.6|0.8 (по умолчанию 0.4), --process "<имя процесса>" (по умолчанию — профиль принтера),
  --gap 3 (зазор между деталями, мм), --margin 12 (отступ от края стола, мм), --no-slice (только раскладка и проект 3MF).

На выходе в --out: plate_N/ (разложенные STL + scheme.png), plate_N.gcode.3mf (Bambu: открывается в окне слайсера и
печатается по сети) или plate_N.gcode (Kobra), plan.md — что на каком столе, время и граммы."""
import argparse
import json
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
import arrange_tight as at  # noqa: E402
from server.services.slicer import parse_gcode_stats, slice_model  # noqa: E402

# раскладка: шаг 2 мм и повороты через 30° (по 1 мм и 15° — минуты на десяток деталей)
FAST = {"step": 2.0, "angles": range(0, 180, 30)}

# принтер -> (имя в слайсере по соплу, стол X, Y, высота, сколько цветов, суффикс профилей Bambu или семейство)
PRINTERS = {
    "a1":     ({"0.4": "Studio Bambu A1 0.4", "0.2": "Studio Bambu A1 0.2"}, 256, 256, 256, 1, "@BBL A1"),
    "a1mini": ({"0.4": "Studio Bambu A1 mini 0.4", "0.2": "Studio Bambu A1 mini 0.2"}, 180, 180, 180, 1, "@BBL A1M"),
    "a2l":    ({n: f"Studio Bambu A2L {n}" for n in ("0.2", "0.4", "0.6", "0.8")}, 330, 320, 325, 4, "@BBL A2L"),
    "k3":     ({"0.4": "Studio Kobra 3"}, 255, 255, 260, 1, "kobra3"),
    "k3-1":   ({"0.4": "Studio Kobra 3-1 Combo"}, 255, 255, 260, 4, "kobra3"),
    "k3-2":   ({"0.4": "Studio Kobra 3-2 Combo"}, 255, 255, 260, 4, "kobra3"),
    "k2max":  ({"0.4": "Studio Kobra 2 Max 0.4", "0.8": "Studio Kobra 2 Max 0.8"}, 420, 420, 500, 1, "kobra2max"),
}


def filament_profile(printer: str, material: str, nozzle: str) -> str:
    """Профиль пластика студии для принтера и сопла (PETG — один Studio PETG Plexiwire, Олег 20.11)."""
    m, sfx = material.upper(), PRINTERS[printer][5]
    if sfx == "kobra3":
        return {"PETG": "Studio PETG Plexiwire @Kobra3"}.get(m, f"Studio {m}")
    if sfx == "kobra2max":
        return {"PETG": "Studio PETG Plexiwire"}.get(m, f"Studio {m}")
    if m == "PETG":
        return f"Studio PETG Plexiwire {sfx}" + (" 0.2 nozzle" if nozzle == "0.2" else "")
    if nozzle == "0.2":  # своих PLA/ABS/TPU для сопла 0.2 нет — системный Generic того же сопла
        # (в Orca 2.4.2 для командной строки A2L нет — у A2L 0.2 берётся Generic того же пластика от A1 0.2)
        return f"Generic {m} {'@BBL A1' if printer == 'a2l' else sfx} 0.2 nozzle"
    if printer == "a2l" and m == "ABS":
        return "Studio ABS @BBL A2L"
    return f"Studio {m} {sfx}"


def default_process(machine: str) -> str:
    from server.services.orca_profiles import resolve
    return resolve("machine", machine)["default_print_profile"]


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("stl", nargs="+", type=Path)
    ap.add_argument("--printer", required=True, choices=PRINTERS)
    ap.add_argument("--nozzle", default="0.4")
    ap.add_argument("--material", default="PETG", help="PETG | PLA | ABS | TPU (один пластик на все детали)")
    ap.add_argument("--filaments", help="несколько пластиков по слотам AMS/ACE, через запятую: PETG,PLA,PLA,PETG")
    ap.add_argument("--part-filament", action="append", default=[], help="деталь.stl=N — номер пластика (с 1) для детали")
    ap.add_argument("--process")
    ap.add_argument("--gap", type=float, default=3.0)
    ap.add_argument("--margin", type=float, default=12.0)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--no-slice", action="store_true")
    a = ap.parse_args()

    machines, bx, by, bz, colors, family = PRINTERS[a.printer]
    if a.nozzle not in machines:
        raise SystemExit(f"{a.printer}: сопла {a.nozzle} нет в профилях (есть {', '.join(machines)})")
    machine = machines[a.nozzle]
    process = a.process or default_process(machine)
    mats = [m.strip() for m in (a.filaments or a.material).split(",")]
    if len(mats) > colors:
        raise SystemExit(f"{a.printer}: пластиков {len(mats)}, а принтер печатает {colors} цвет(ом)")
    fils = [filament_profile(a.printer, m, a.nozzle) for m in mats]
    part_fil = {k: int(v) for k, v in (s.rsplit("=", 1) for s in a.part_filament)}

    parts, bed = [], min(bx, by)  # раскладка — в квадрат по меньшей стороне стола (A2L 330×320 -> 320)
    for f in a.stl:
        t = at.read_stl(f)
        t = t - [0, 0, t[:, :, 2].min()]
        h = t[:, :, 2].max()
        if h > bz:
            raise SystemExit(f"{f.name}: высота {h:.1f} мм больше высоты печати {bz} мм — повернуть или разрезать")
        c = t[:, :, :2].reshape(-1, 2).mean(axis=0)
        t = t - [c[0], c[1], 0]
        parts.append({"name": f.stem, "file": f.name, "tris": t, "shape": at.footprint(t), "h": h,
                      "fil": part_fil.get(f.name, part_fil.get(f.stem, 1))})

    # столы: крупные первыми; на стол — самая длинная голова списка, которая помещается (поиск делением пополам:
    # раскладка медленная, перебирать по одной детали — минуты); деталь, не влезающая на пустой стол, — ошибка
    def fits(group: list[dict]) -> bool:
        try:
            at.place([dict(q) for q in group], bed, a.gap, a.margin, **FAST)
            return True
        except SystemExit:
            return False

    rest, plates = sorted(parts, key=lambda q: -q["shape"].area), []
    for p in rest:
        if not fits([p]):
            raise SystemExit(f"{p['file']}: не помещается на стол {bx}×{by} мм с отступом {a.margin} мм — "
                             f"повернуть, разрезать или другой принтер")
    while rest:
        lo, hi = 1, len(rest)                  # lo — точно помещается
        while lo < hi:
            mid = (lo + hi + 1) // 2
            lo, hi = (mid, hi) if fits(rest[:mid]) else (lo, mid - 1)
        plates.append(rest[:lo])
        rest = rest[lo:]

    a.out.mkdir(parents=True, exist_ok=True)
    plan = [f"# {a.printer}, сопло {a.nozzle}: {machine} / {process}", f"Пластики: {', '.join(fils)}", ""]
    for i, pl in enumerate(plates, 1):
        at.place(pl, bed, a.gap, a.margin, **FAST)
        d = a.out / f"plate_{i}"
        shutil.rmtree(d, ignore_errors=True)
        files = []
        for q in pl:
            import math
            import numpy as np
            r = math.radians(q["angle"])
            rot = np.array([[math.cos(r), -math.sin(r), 0], [math.sin(r), math.cos(r), 0], [0, 0, 1]])
            out = d / f"{q['name']}.stl"
            at.write_stl(out, q["tris"] @ rot.T + [q["dx"], q["dy"], 0])
            files.append(out)
        at.scheme(pl, bed, a.gap, d / "scheme.png")
        line = f"## Стол {i}: {', '.join(q['file'] for q in pl)}"
        is_bambu = family.startswith("@BBL")
        target = f"plate_{i}.gcode.3mf" if is_bambu else None
        if a.no_slice:
            r = slice_model(files, machine, process, fils, d, arrange=False, slice_=False,
                            filament_ids=[q["fil"] for q in pl] if len(fils) > 1 else None, export_3mf=f"plate_{i}.3mf",
                            allow_mix_temp=len(fils) > 1)
            line += f" — проект {d / f'plate_{i}.3mf'} ({'ок' if r.returncode == 0 else 'ошибка ' + r.stderr[-200:]})"
        else:
            r = slice_model(files, machine, process, fils, d, arrange=False, export_3mf=target,
                            filament_ids=[q["fil"] for q in pl] if len(fils) > 1 else None,
                            allow_mix_temp=len(fils) > 1)
            g = d / "plate_1.gcode"
            if r.returncode != 0 or not g.exists():
                line += f" — ОШИБКА нарезки: {(r.stderr or r.stdout)[-300:]}"
            else:
                s = parse_gcode_stats(g)
                gc = a.out / f"plate_{i}.gcode"
                shutil.copy(g, gc)
                if target and (d / target).exists():
                    shutil.copy(d / target, a.out / target)
                line += (f" — {s.get('time_s', 0) / 3600:.1f} ч, {s.get('weight_g', '?')} г; "
                         f"{a.out / (target or gc.name)}")
        plan.append(line)
        print(line)
    (a.out / "plan.md").write_text("\n".join(plan) + "\n", encoding="utf-8")
    (a.out / "plan.json").write_text(json.dumps(
        {"printer": a.printer, "nozzle": a.nozzle, "machine": machine, "process": process, "filaments": fils,
         "plates": [[{"file": q["file"], "filament": q["fil"], "angle": q["angle"]} for q in pl] for pl in plates]},
        ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
