# Рекомендация длины каждого винта по замеру (screw_audit.json) -> screw_recommend.json
import json, collections, sys
r = json.load(open('G:/GEC/PAROL/3D/tools/screw_audit.json', encoding='utf-8'))
STD = {"M2": [4, 5, 6, 8, 10, 12], "M3": [6, 8, 10, 12, 16, 20, 25, 30, 35, 40], "M4": [8, 10, 12, 16, 20, 25, 30, 35, 40, 50]}
NUT = {"M2": 1.6, "M3": 2.4, "M4": 3.2}
ENG = {"M2": 3.5, "M3": 5.0, "M4": 7.0}     # зацепление: латунная вставка M3x5,7 / M4x8 или резьба в металле
def up(t, need):
    return next((l for l in STD[t] if l >= need - 0.2), STD[t][-1])
out = []
for x in r:
    t, L = x['type'], x['L']; seg = [s for s in x['seg']]
    # объединяем соприкасающиеся сегменты (зазор < 1,6 мм)
    m = []
    for a, b, o, k in seg:
        if m and a - m[-1][1] < 1.6 and m[-1][4] == o: m[-1][1] = max(m[-1][1], b); m[-1][2].append((o, k))
        else: m.append([a, b, [(o, k)], None, o])
    note = ""; need = None
    if not m:
        status = "нет_замера"
    else:
        a0 = m[0][0]; end = m[-1][1]; last = m[-1]
        kinds = [k for o, k in last[2]]
        metal = any(k in ("motor", "gearbox", "pulley", "coupler", "bearing", "sensor") for k in kinds)
        if end > L + 5.9:      # материал продолжается далеко за кончиком: резьба в детали (слепое отверстие)
            seat = last[0]
            eng = 4.0 if metal else ENG[t]
            need = max(seat, a0) + eng if False else seat + eng
            status = "слепое"
            avail = None
        else:
            # проходит насквозь: гайка/вставка с обратной стороны
            need = end + NUT[t] + 1.0
            status = "сквозное"
        note = "|".join(sorted(set(o for o, k in last[2])))[:50]
    rec = up(t, need) if need else L
    out.append(dict(x, status=status, need=None if need is None else round(need, 1), rec=rec, rec_type=t))
json.dump(out, open('G:/GEC/PAROL/3D/tools/screw_recommend.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=0)
c = collections.Counter((o['status']) for o in out); print(c)
d = collections.Counter((o['type'], o['L'], o['rec']) for o in out)
for k, v in sorted(d.items()): print(k, v)
