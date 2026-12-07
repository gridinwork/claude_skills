---
name: blender-toolbox
description: Blender Toolbox - библиотека покупных компонентов для сборок в Blender (аналог Toolbox в SolidWorks) - винты, гайки, латунные вставки, подшипники, моторы NEMA17, редуктор, муфта, шкивы, ремни, датчики с размерами, наличием и STL-моделями; размеры отверстий под компонент, подбор винта, вставка модели в сцену, ведомость. Использовать, когда в Blender нужно вставить крепёж или покупную деталь, узнать размер отверстия или кармана, проверить наличие, добавить новый компонент по замеру.
---

# Blender Toolbox

Навык для **Blender**. Единица длины в сцене - мм.

## Состав
- `components/<id>.json` - по одному файлу на компонент (id, category, name, dims, stl, stock, qty, source, note, use)
- `models/*.stl` - модели, пути в карточках относительные
- `catalog.json` - правила отверстий и правило владельца по крепежу
- `scripts/toolbox.py` - функции, `scripts/validate.py` - проверка каталога

## Использование
```python
import sys, os; sys.path.insert(0, os.path.expanduser("~/.claude/skills/blender-toolbox/scripts"))
import toolbox as T
T.items("bearing"); T.get("nut_M3_hex")
T.hole_for("insert_M3_brass_3p6x4")
T.suggest_screw(stack=4, into="insert")
T.add("motor_NEMA17_L40_17HS44-01", location=(0, 0, 0))   # только внутри Blender
T.bom()
```
`place_in_hole` (поставить соосно в отверстие детали) требует навык `gec-assembly` в `sys.path`; без него остальное работает, допуски берутся профиля «точный».

## Правка из разных источников
Источник правды - https://github.com/gridinwork/claude_skills, папка `skills/blender-toolbox` (репозиторий открытый).
1. `git pull` перед правкой.
2. Новый компонент: `T.register(id, category, name, dims, stl, stock, source)` в клоне репозитория; наличие: `T.set_stock(id, qty)`.
3. `source`: замер владельца / чертёж продавца / стандарт / оценка. Оценку не выдавать за замер.
4. `python -X utf8 scripts/validate.py` должен вывести OK.
5. commit + push. Если push отклонён: `git pull --rebase`; конфликт возможен только при правке одной и той же карточки - сверить размеры и оставить замер.
6. Скопировать папку в `~/.claude/skills/blender-toolbox` на этом компьютере.

Не публиковать: цены, адреса, продавцов с личными данными, клиентские детали, чужие модели без права распространения.
