"""Everything about THIS product that the pipeline needs: names, beds, disassembly order, manual.  build.py, slice_report.py and the others stay unchanged."""
from . import parts as X

TITLE = "ДЕМО"                 # name on documents
SLUG = "DEMO"                  # latin, for file names

RU = {"BASE": "основание", "SIDE": "боковая панель", "FRONT": "передняя панель со стеклом", "REAR": "задняя панель", "LID": "крышка", "WALL_PIN": "распорный штифт стенки", "POST": "стойка крышки"}
ZONE_RU = {"body": "основа", "stripe": "полоса", "ring": "ободок", "text": "надпись", "lens": "стекло", "stripes": "полосы"}
COLOR_RU = {X.RED: "красный", X.BLUE: "синий", X.LIME: "салатовый", X.WHITE: "белый", X.BLACK: "чёрный", X.GREY: "серый", X.SILVER: "серебристый", X.CLEAR: "прозрачный", X.TPU: "чёрный"}

# One bed = one printer + one set of spools (at most 4): (number, name, material, spools, rows of (part, degrees about Z), note, printer, folder)
# Printers: A2L big one-colour parts, A1 multicolour with the AMS, A1M small parts.  Put parts that share a base colour together.
PLATES = [
    ("01", "ПЕРЕД_И_ЗАД", "PLA, цветной и прозрачный", [X.RED, X.BLUE, X.LIME, X.CLEAR], [[("FRONT", 90)], [("REAR", 90)]], "Стекло прозрачное насквозь, остальное рельеф сверху.", "A1", "1_ЧЕТЫРЁХЦВЕТНЫЕ_A1"),
    ("02", "БОКА_И_КРЫШКА", "PLA", [X.RED, X.LIME, X.BLUE], [[("SIDE", 0)], [("SIDE", 0)], [("LID", 0)]], "Рельеф начинается с высоты 3 мм.", "A1", "1_ЧЕТЫРЁХЦВЕТНЫЕ_A1"),
    ("03", "ОСНОВАНИЕ", "PLA", [X.GREY], [[("BASE", 0)]], "Один цвет.", "A1", "2_СЕРЫЙ_PLA"),
    ("04", "КРЕПЁЖ", "PLA", [X.GREY], [[("POST", 0), ("POST", 0), ("POST", 0), ("POST", 0)], [("WALL_PIN", 0), ("WALL_PIN", 0), ("WALL_PIN", 0)], [("WALL_PIN", 0), ("WALL_PIN", 0), ("WALL_PIN", 0)], [("WALL_PIN", 0), ("WALL_PIN", 0)]], "Лежат плашмя, слои вдоль детали.", "A1M", "2_СЕРЫЙ_PLA"),
]

INSIDE = {"BASE", "WALL_PIN", "POST"}              # parts shown with the body hidden in their "place on the product" picture
BODY_GROUPS = {"SIDE", "FRONT", "REAR", "LID"}     # the body that is hidden
VIEW = {"REAR": "iso_rear"}                        # camera for a part, default iso
INSIDE_GROUPS = ("BASE", "WALL_PIN", "POST")       # picture of the insides
IGNORE_CLASH = [("POST", "LID")]                   # names of GROUPS with an intended press fit, everything else is checked

# Blender: FIXED_GROUP stays, stages fly away in this order, the reverse is the assembly.  In a flight (dx, dy, dz) "S100" means 100 mm with the sign of the part's y: left and right parts go apart.
FIXED_GROUP = "BASE"
STAGES = [
    ("Крышка", ["LID"], (0, 0, 70)),
    ("Стойки", ["POST"], (0, 0, 35)),
    ("Передняя панель", ["FRONT"], (90, 0, 0)),
    ("Задняя панель", ["REAR"], (-90, 0, 0)),
    ("Боковые панели", ["SIDE"], (0, "S90", 0)),
    ("Штифты", ["WALL_PIN"], (0, 0, 45)),
]

# Manual: (title, bullets, ghost groups, ghost refs, new groups with explode, new refs, view)
STEPS = [
    ("Штифты в основание", ["Вставьте 8 штифтов сверху в щели пола: снизу щёлкнет стрелка, заплечик ляжет на пол."], ["BASE"], [], [("WALL_PIN", (0, 0, 25))], [], "iso"),
    ("Стойки", ["Вставьте 4 стойки снизу через пол, плоский фланец упрётся в пол снизу."], ["BASE", "WALL_PIN"], [], [("POST", (0, 0, -20))], [], "iso"),
    ("Стенки", ["Прижмите панель к штифтам: стрелки проходят сквозь окна и щёлкают снаружи. Панель зажата между заплечиком и стрелкой.", "Светодиод 5 мм, если нужен, вставьте в гнездо стекла с внутренней стороны."],
     ["BASE", "WALL_PIN", "POST"], [], [("SIDE", (0, 40, 0)), ("FRONT", (40, 0, 0)), ("REAR", (-40, 0, 0))], [], "iso"),
    ("Крышка", ["Опустите крышку: края стенок входят в пазы снизу, стойки щёлкают сверху. Стойки чуть короче нужного, поэтому всё стянуто без дребезга."],
     ["BASE", "WALL_PIN", "POST", "SIDE", "FRONT", "REAR"], [], [("LID", (0, 0, 40))], [], "iso"),
]
BOUGHT = [("Покупных деталей нет", "-")]
WIRES = []
