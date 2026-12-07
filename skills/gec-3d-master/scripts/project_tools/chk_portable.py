import bpy
print("IMAGES", [(i.name, i.filepath, i.packed_file is not None) for i in bpy.data.images if i.source == "FILE"])
print("LIBS", [l.filepath for l in bpy.data.libraries]); print("FONTS", [f.filepath for f in bpy.data.vector_fonts]); print("SOUNDS", len(bpy.data.sounds))
print("CACHE", [m.name for m in bpy.data.cache_files])
print("OBJ", len(bpy.data.objects), "MESH", len(bpy.data.meshes))
