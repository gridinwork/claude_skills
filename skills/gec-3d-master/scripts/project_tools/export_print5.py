# (вариант для блока 4) blender -b PAROL6_assembly.blend --python export_print4.py : STL печатных деталей блока 4 (в системе координат самой детали, как исходные STL) -> PRINT_blocks1-3/<папка>/
import bpy, os, json, re, struct, numpy as np
OUT = "G:/GEC/PAROL/PRINT_block5"
ROOT = {"base_link": 1, "J_L1": 2, "J_L2": 3, "J_L3": 4, "J_L4": 5, "J_L5": 6, "J_L6": 7, "Концевой_узел_G": 7}
FOLD = {5: "5_Предплечье_J4_J5"}
OVR = {"J4_output_pulley": 4, "J4_bearing_backplate": 4}
def block_of(o):
    p = o
    while p:
        if p.name in OVR: return OVR[p.name]
        if p.name in ROOT: return ROOT[p.name]
        p = p.parent
    return None
rows = []
for o in bpy.data.objects:
    if o.type != "MESH" or o.hide_viewport or o.name.startswith(("hole_", "URDF_", "wt_", "Стол", "rail_", "Рельс_", "Болт_", "Вставка_", "Гайка_")): continue
    if not (o.get("source_file") or o.get("printed")) or str(o.get("hardware_model", "") or ""): continue
    b = block_of(o)
    if b not in FOLD: continue
    me = o.data; me.calc_loop_triangles()
    V = np.empty(len(me.vertices) * 3, dtype=np.float32); me.vertices.foreach_get("co", V); V = V.reshape(-1, 3)
    T = np.empty(len(me.loop_triangles) * 3, dtype=np.int32); me.loop_triangles.foreach_get("vertices", T); T = T.reshape(-1, 3)
    sc = np.array(o.scale); V = V * sc
    tri = V[T]; n = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0]); ln = np.linalg.norm(n, axis=1); ln[ln == 0] = 1; n = (n / ln[:, None]).astype(np.float32)
    rec = np.zeros(len(T), dtype=[("n", "<f4", 3), ("v", "<f4", (3, 3)), ("a", "<u2")]); rec["n"] = n; rec["v"] = tri.astype(np.float32)
    d = os.path.join(OUT, FOLD[b]); os.makedirs(d, exist_ok=True)
    name = re.sub(r"[^\w\-\.]+", "_", o.name) + ".stl"
    with open(os.path.join(d, name), "wb") as f:
        f.write(b"PAROL6 print".ljust(80, b" ")); f.write(struct.pack("<I", len(T))); f.write(rec.tobytes())
    mn = tri.reshape(-1, 3).min(axis=0); mx = tri.reshape(-1, 3).max(axis=0)
    rows.append((FOLD[b], name, len(T), [round(float(x), 1) for x in (mx - mn)], str(o.get("source_file", ""))))
    print("EXP", FOLD[b], name, len(T))
json.dump(rows, open(OUT + "/_list.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("EXPORT_OK", len(rows))
