"""Seçili ağları başka bir .blend'den bu dosyaya nakleder ve iki LOD FBX'ini yeniden yazar (Faz 8a).

  blender -b Art/Characters/TeacherFemale/TeacherFemale.blend -P Tools/blender/mesh_transplant.py -- \
      <kaynak.blend> female Outfit Outfit_LOD1

Neden: yeniden derleme (A→C3) gövde, baş, göz, saç ve elbiseyi birebir üretir; başörtüsü ve küpe LOD1 ise commit'teki
sürümden birkaç mm farklı çıkar (sonradan eklenen kodlar). Değişmesi istenen yalnız elbise olduğundan commit'teki
.blend korunur, yalnız adı verilen nesnelerin ağ verisi (köşe grupları ve ağırlıklar dahil) kaynaktakiyle değiştirilir;
nesne, değiştirici (Armature), ebeveyn ve malzemeler aynı kalır. FBX ayarları sleeve_lining.export ile aynıdır.
"""
import os
import re
import sys

import bpy
import numpy as np

argv = sys.argv[sys.argv.index("--") + 1:]
SRC, NAMES = argv[0], argv[2:]  # argv[1]: female/male (bilgi)
NAME = os.path.splitext(os.path.basename(bpy.data.filepath))[0]
ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
RIG = bpy.data.objects["Armature"]

with bpy.data.libraries.load(SRC) as (src, dst):
    dst.objects = [n for n in src.objects if n in NAMES]
new = {re.sub(r"\.\d{3}$", "", o.name): o for o in dst.objects if o}

for n in NAMES:
    tgt, s = bpy.data.objects[n], new[n]
    assert (np.array(tgt.matrix_world) - np.array(s.matrix_world)).__abs__().max() < 1e-6, n
    old = tgt.data
    me = s.data
    for i, m in enumerate(me.materials):
        me.materials[i] = bpy.data.materials[re.sub(r"\.\d{3}$", "", m.name)]
    tgt.vertex_groups.clear()
    for g in s.vertex_groups:
        tgt.vertex_groups.new(name=g.name)
    tgt.data = me
    me.name = old.name
    bpy.data.meshes.remove(old)
    print("NAKİL", n, len(me.vertices), "köşe", sum(len(p.vertices) - 2 for p in me.polygons), "üçgen",
          len(tgt.vertex_groups), "grup")

for o in list(dst.objects):
    if o:
        bpy.data.objects.remove(o)
bpy.data.orphans_purge(do_recursive=True)


def export(lod, objs):
    """sleeve_lining.export ile aynı: iki LOD dosyasında da aynı nesne adları."""
    renamed = []
    for o in objs:
        if o.name.endswith("_LOD1"):
            base = o.name[:-5]
            other = bpy.data.objects.get(base)
            if other:
                other.name = base + "_tmp"
                renamed.append((other, base))
            o.name = base
    bpy.ops.object.select_all(action='DESELECT')
    RIG.select_set(True)
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = RIG
    path = os.path.join(ROOT, "Assets", "Characters", NAME, "%s_%s.fbx" % (NAME, lod))
    bpy.ops.export_scene.fbx(
        filepath=path, use_selection=True, object_types={'ARMATURE', 'MESH'},
        global_scale=1.0, apply_unit_scale=True, apply_scale_options='FBX_SCALE_ALL',
        axis_forward='-Z', axis_up='Y', bake_space_transform=True,
        use_mesh_modifiers=False, mesh_smooth_type='FACE', use_tspace=False,
        add_leaf_bones=False, primary_bone_axis='Y', secondary_bone_axis='X',
        use_armature_deform_only=False, armature_nodetype='NULL',
        bake_anim=False, path_mode='STRIP', embed_textures=False)
    for o in objs:
        if not o.name.endswith("_LOD1") and lod == "LOD1":
            o.name = o.name + "_LOD1"
    for other, base in renamed:
        other.name = base
    print("FBX", path, os.path.getsize(path))


def lod_meshes(lod):
    c = bpy.data.collections[NAME + "_" + lod]
    return [o for o in c.objects if o.type == 'MESH' and o.vertex_groups]


bpy.ops.wm.save_mainfile(compress=True)
export("LOD0", lod_meshes("LOD0"))
export("LOD1", lod_meshes("LOD1"))
bpy.ops.wm.save_mainfile(compress=True)
