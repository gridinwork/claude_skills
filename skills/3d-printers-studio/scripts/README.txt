Копии скриптов проекта G:\AI_Soft\3D_printers (21.11.2026). Запускать из проекта (нужны его .venv, профили slicer\ и OrcaSlicer в tools\):
  cd /d G:\AI_Soft\3D_printers
  .venv\Scripts\python -X utf8 scripts\plate_for_printer.py --printer a1mini --out data\out\<имя> <файлы.stl>
plate_for_printer.py - проверка габарита, раскладка по столам, нарезка профилями студии, plan.md (печать не запускает).
arrange_tight.py     - плотная раскладка STL на квадратном столе (используется plate_for_printer.py).
Если скрипты в проекте новее - верны они.
