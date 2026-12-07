import bpy, sys
a=sys.argv[sys.argv.index("--")+1:]
c=bpy.data.objects["УПРАВЛЕНИЕ_суставами"]; c.animation_data.action=None
for k,v in zip(("J1","J2","J3","J4","J5","J6"),[float(x) for x in a[:6]]): c[k]=v
c.update_tag(); bpy.context.view_layer.update()
import runpy
