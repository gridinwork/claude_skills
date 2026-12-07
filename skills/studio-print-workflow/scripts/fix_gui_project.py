"""Готовит проект 3MF, сохранённый окном OrcaSlicer, к нарезке из командной строки.

- дописывает <model_instance> в <plate> (без них CLI 2.5 пишет «file ... empty»);
- включает поддержки tree(auto) (правило студии: поддержки всегда), --no-support чтобы не трогать.

python fix_gui_project.py ВХОД.3mf ВЫХОД.3mf [--no-support]
Затем: orca-slicer.exe --slice 1 --allow-newer-file --allow-mix-temp --export-3mf out.gcode.3mf --outputdir <папка> ВЫХОД.3mf
"""
import json
import re
import sys
import zipfile


def main() -> None:
    src, dst = sys.argv[1], sys.argv[2]
    support = "--no-support" not in sys.argv
    zi = zipfile.ZipFile(src)
    ids = re.findall(r'<item objectid="(\d+)"', zi.read("3D/3dmodel.model").decode("utf-8"))
    with zipfile.ZipFile(dst, "w", zipfile.ZIP_DEFLATED) as zo:
        for it in zi.infolist():
            data = zi.read(it.filename)
            if it.filename == "Metadata/model_settings.config":
                s = data.decode("utf-8", "surrogateescape")
                if "<model_instance>" not in s:
                    block = "".join(
                        "    <model_instance>\n"
                        f'      <metadata key="object_id" value="{o}"/>\n'
                        '      <metadata key="instance_id" value="0"/>\n'
                        f'      <metadata key="identify_id" value="{1000 + int(o)}"/>\n'
                        "    </model_instance>\n" for o in ids)
                    s = s.replace("  </plate>", block + "  </plate>", 1)
                data = s.encode("utf-8", "surrogateescape")
            elif it.filename == "Metadata/project_settings.config" and support:
                cfg = json.loads(data)
                cfg["enable_support"] = "1"
                cfg["support_type"] = "tree(auto)"
                data = json.dumps(cfg, indent=4, ensure_ascii=False).encode("utf-8")
            zo.writestr(it, data)
    print(f"объекты: {ids}; поддержки: {'вкл' if support else 'как в файле'} -> {dst}")


if __name__ == "__main__":
    main()
