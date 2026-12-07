# Проверка каталога перед commit: python -X utf8 validate.py
import json, os, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
bad = []; seen = 0; used = set()
for fn in sorted(os.listdir(os.path.join(ROOT, "components"))):
    try: it = json.load(open(os.path.join(ROOT, "components", fn), encoding="utf-8"))
    except Exception as e: bad.append("%s: не читается (%s)" % (fn, e)); continue
    seen += 1
    miss = [k for k in ("id", "category", "name", "dims", "stock", "source") if k not in it]
    if miss: bad.append("%s: нет полей %s" % (fn, miss)); continue
    if fn != it["id"] + ".json": bad.append("%s: имя файла не совпадает с id" % fn)
    if it["stock"] not in ("в наличии", "нет в наличии", "не подтверждено"): bad.append("%s: stock %r" % (fn, it["stock"]))
    s = it.get("stl")
    if s:
        used.add(os.path.basename(s))
        if os.path.isabs(s) or not os.path.exists(os.path.join(ROOT, s)): bad.append("%s: модель %s не найдена или путь не относительный" % (fn, s))
extra = sorted(set(os.listdir(os.path.join(ROOT, "models"))) - used)
if extra: bad.append("модели без карточки: %s" % extra)
print("\n".join(bad) if bad else "OK: %d компонентов, %d моделей" % (seen, len(used)))
sys.exit(1 if bad else 0)
