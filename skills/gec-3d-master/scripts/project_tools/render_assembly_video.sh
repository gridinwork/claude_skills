#!/bin/bash
# Рендер видео пошаговой сборки: 3 процесса Blender параллельно, шаг 2 кадра (12 к/с), затем ffmpeg.
B="/c/Program Files/Blender Foundation/Blender 4.5/blender.exe"
F="G:/GEC/PAROL/3D/PAROL6_assembly_steps.blend"
S="G:/GEC/PAROL/3D/tools/render_assembly_frames.py"
P="G:/GEC/PAROL/3D/screenshots/asm_frames/f_"
"$B" --background "$F" --python "$S" -- "$P" 960 range:1:1822:2 > /tmp/r1.log 2>&1 &
"$B" --background "$F" --python "$S" -- "$P" 960 range:1823:3646:2 > /tmp/r2.log 2>&1 &
"$B" --background "$F" --python "$S" -- "$P" 960 range:3647:5468:2 > /tmp/r3.log 2>&1 &
wait
cd /g/GEC/PAROL/3D/screenshots/asm_frames
ffmpeg -y -framerate 12 -pattern_type glob -i 'f_*.png' -c:v libx264 -pix_fmt yuv420p -crf 22 "G:/GEC/PAROL/PAROL6_пошаговая_сборка.mp4" > /tmp/ff.log 2>&1
echo VIDEO_DONE
