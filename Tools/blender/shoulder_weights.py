"""Faz 7: omuz başı ağırlıklarını uzayda yumuşatır (kol kalkınca omuz üstünde kırış/çukur ve köşeli gölge olmasın).

blender -b Art/Characters/<Ad>/<Ad>.blend -P Tools/blender/shoulder_weights.py -- <kadın|erkek> [--dry]

Kol kalkınca omuz başındaki köşeler köprücük (Shoulder), göğüs (Spine2), kol yardımcısı (ArmTwist) ve üst kol (Arm)
arasında karışır. Geçiş dar bir bantta olunca (her köşe kendi ağırlığını kaynaktan ayrı ayrı almış) doğrusal
deri bağlamada bant boyunca kiriş oluşur: omuzun üstünde ince, koyu bir kırış ve köşeli gölge.

Yöntem (dinlenme pozunda şekil değişmez; yalnız ağırlıklar):
  - Her omuzda bölge: kol ekleminden (Arm başı) R_IN içinde tam, R_OUT'ta sıfır (smoothstep), yalnız bu dört
    kemikten ağırlığı olan köşeler.
  - Alan: LOD0'daki tüm deforme olan ağların (deri, kıyafet, örtü) bölge köşelerinin ağırlıkları; her köşenin yeni
    dört-kemik dağılımı bu bulutun Gauss ortalaması (σ = SIGMA, uzayda; ağdan bağımsız: üst üste katmanlar —
    gömlek/ceket, deri/elbise — aynı noktada aynı ağırlığı alır, birbirinin içinden çıkmaz).
  - Dört kemiğin toplam payı köşede korunur (diğer kemikler değişmez), en çok 4 kemik (kılavuz), toplam 1.
  - LOD1 aynı alanla (LOD0 bulutu) güncellenir.
Ardından .blend kaydedilir ve iki FBX c3_finalize.py ile aynı ayarlarla yeniden yazılır.
"""
import os
import sys

import bpy
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import teacher_spec as S  # noqa: E402

argv = sys.argv[sys.argv.index("--") + 1:]
WHO = argv[0]
DRY = "--dry" in argv
P = "mixamorig:"
SPEC = S.SHOULDER_SMOOTH[WHO]
NAME = os.path.splitext(os.path.basename(bpy.data.filepath))[0]
RIG = bpy.data.objects["Armature"]


def smoothstep(a, b, x):
    t = np.clip((x - a) / (b - a), 0.0, 1.0)
    return t * t * (3 - 2 * t)


def lod_meshes(lod):
    c = bpy.data.collections[NAME + "_" + lod]
    return [o for o in c.objects if o.type == 'MESH' and o.vertex_groups]


def joint_groups(side):
    return [P + "Spine2", P + side + "Shoulder", P + side + "ArmTwist", P + side + "Arm"]


def read(o, names):
    """Köşe konumları (dünya) ve [köşe, len(names)] ağırlık dizisi + tüm grupların sözlükleri."""
    mw = o.matrix_world
    idx = {g.name: g.index for g in o.vertex_groups}
    cols = {idx[n]: k for k, n in enumerate(names) if n in idx}
    pos = np.array([tuple(mw @ v.co) for v in o.data.vertices])
    W = np.zeros((len(o.data.vertices), len(names)))
    for v in o.data.vertices:
        for g in v.groups:
            k = cols.get(g.group)
            if k is not None:
                W[v.index, k] = g.weight
    return pos, W


def field(side):
    """LOD0 bulutu: bölgedeki tüm köşelerin konumu ve dört-kemik ağırlık dağılımı (normalleştirilmiş) + payı."""
    names = joint_groups(side)
    A = np.array(tuple(RIG.matrix_world @ RIG.data.bones[P + side + "Arm"].head_local))
    pts, ws = [], []
    for o in lod_meshes("LOD0"):
        pos, W = read(o, names)
        s = W.sum(1)
        m = (np.linalg.norm(pos - A, axis=1) < SPEC["r_out"] + 2.5 * SPEC["sigma"]) & (s > 1e-3)
        pts.append(pos[m])
        ws.append(W[m] / s[m, None])
    return A, names, np.concatenate(pts), np.concatenate(ws)


def smooth_lod(lod, fields):
    stats = {}
    for o in lod_meshes(lod):
        changed, worst = 0, 0.0
        for side, (A, names, fp, fw) in fields.items():
            pos, W = read(o, names)
            share = W.sum(1)
            d = np.linalg.norm(pos - A, axis=1)
            fall = 1.0 - smoothstep(SPEC["r_in"], SPEC["r_out"], d)
            # yalnız üst kol/köprücük karışımı olan (kol kemiğine az da olsa bağlı) köşeler
            arm = W[:, 2] + W[:, 3]
            sel = np.where((fall > 1e-3) & (share > 1e-3) & (arm > 1e-3))[0]
            if len(sel) == 0:
                continue
            new = {}
            for i in sel:
                d2 = np.sum((fp - pos[i]) ** 2, axis=1)
                k = np.exp(-0.5 * d2 / SPEC["sigma"] ** 2)
                k[d2 > (2.5 * SPEC["sigma"]) ** 2] = 0.0
                if k.sum() < 1e-6:
                    continue
                dist = (k[:, None] * fw).sum(0) / k.sum()
                cur = W[i] / share[i]
                mix = cur + (dist - cur) * fall[i]
                new[int(i)] = mix * share[i]
            groups = {g.name: g for g in o.vertex_groups}
            for n in names:
                if n not in groups:
                    groups[n] = o.vertex_groups.new(name=n)
            gname = {g.index: g.name for g in o.vertex_groups}
            for i, w4 in new.items():
                v = o.data.vertices[i]
                cur = {gname[g.group]: g.weight for g in v.groups}
                for k_, n in enumerate(names):
                    cur[n] = float(w4[k_])
                # en çok 4 kemik, toplam 1
                top = sorted(((w, n) for n, w in cur.items() if w > 1e-4), reverse=True)[:4]
                tot = sum(w for w, _ in top)
                keep = {n: w / tot for w, n in top}
                for n in list(cur):
                    if n in keep:
                        groups[n].add([i], keep[n], 'REPLACE')
                    elif any(g.group == groups[n].index for g in v.groups):
                        groups[n].remove([i])
                worst = max(worst, float(np.abs(w4 - W[i]).max()))
                changed += 1
        stats[o.name] = (changed, round(worst, 3))
    return stats


if not os.environ.get("NOOP"):          # NOOP=1: yalnız yeniden dışa aktarım (kıyas için)
    fields = {side: field(side) for side in ("Left", "Right")}
    for lod in ("LOD0", "LOD1"):
        print("OMUZ AĞIRLIK", lod, smooth_lod(lod, fields))

# en çok 4 etki denetimi
for o in lod_meshes("LOD0") + lod_meshes("LOD1"):
    n = max((sum(1 for g in v.groups if g.weight > 1e-4) for v in o.data.vertices), default=0)
    assert n <= 4, (o.name, n)

if DRY:
    out = os.environ.get("OMUZ_BLEND")
    if out:
        bpy.ops.wm.save_as_mainfile(filepath=out, compress=True, copy=True)
        print("KOPYA", out)
    sys.exit(0)

if not os.environ.get("FBX_OUT"):
    bpy.ops.wm.save_as_mainfile(filepath=bpy.data.filepath, compress=True, relative_remap=True)


def export(lod, objs):
    """c3_finalize.export ile aynı: iki LOD dosyasında da aynı nesne adları."""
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
    out = os.environ.get("FBX_OUT") or os.path.join(HERE, "..", "..", "Assets", "Characters", NAME)
    path = os.path.join(out, "%s_%s.fbx" % (NAME, lod))
    bpy.ops.export_scene.fbx(
        filepath=os.path.abspath(path), use_selection=True, object_types={'ARMATURE', 'MESH'},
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


export("LOD0", lod_meshes("LOD0"))
export("LOD1", lod_meshes("LOD1"))
