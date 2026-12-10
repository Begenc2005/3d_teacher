"""Faz 4e: avuç normalini elin eklem çerçevesinde ölçer (clips_spec.PALM_NF; Unity TeacherPalmTests aynısını yapar).

    blender -b Art/Characters/TeacherMale/TeacherMale.blend -P Tools/blender/anim/palm_normals.py
    blender -b Art/Characters/TeacherFemale/TeacherFemale.blend -P Tools/blender/anim/palm_normals.py

Bağlama pozunda, LOD0 "Body" ağında el kemiğine ağırlığı > 0,9 olan köşelerin en ince ekseni (PCA) avuç
normalidir; işareti parmak kıvrımı yönünde (orta parmak 1 -> 3, f'ye dik bileşen; avuç içi). Normal elin eklem
çerçevesinde verilir: f = bilek -> orta parmak kökü, a = serçe kökü -> işaret kökü (f'ye dik), u = f x a. Bu çerçeve
elle birlikte döner, kemik yuvarlanmasından ve A-poz/doğal duruş farkından bağımsızdır. Eklemlerin çapraz
çarpımı (bilek, işaret, serçe) avucun kubbesi yüzünden sol elde yükselişi ~20° az gösterdiği için kullanılmaz.

Not: el köşe bulutunun en küçük iki ekseni birbirine yakın (tekil değerler ~0,104 / 0,096); en ince eksen
köşe kümesindeki küçük farklara duyarlıdır (Unity'nin dikiş köşeleriyle yeniden ölçmek başka bir eksen verir).
Bu yüzden değerler bir kez burada ölçülür ve tanım olarak sabittir: clips_spec.PALM_NF ve Unity
TeacherPalmTests aynı sayıları kullanır (Unity'de u bileşeninin işareti ters: sol elli koordinatlar).
"""
import bpy
import numpy as np

P = "mixamorig:"
rig = next(o for o in bpy.data.objects if o.type == 'ARMATURE')
body = next(o for o in bpy.data.objects if o.type == 'MESH' and o.name.split(".")[0] == "Body"
            and not o.name.endswith("LOD1"))
M = rig.matrix_world


def joint(side, name):
    return np.array(M @ rig.data.bones[P + side + name].head_local)


out = {}
for side in ("Left", "Right"):
    gi = body.vertex_groups[P + side + "Hand"].index
    pts = np.array([tuple(body.matrix_world @ v.co) for v in body.data.vertices
                    if any(g.group == gi and g.weight > 0.9 for g in v.groups)])
    c0 = pts.mean(0)
    n = np.linalg.svd(pts - c0)[2][2]
    wr, ix, md, pk = (joint(side, j) for j in ("Hand", "HandIndex1", "HandMiddle1", "HandPinky1"))
    f = (md - wr) / np.linalg.norm(md - wr)
    a = ix - pk
    a = a - f * a.dot(f)
    a /= np.linalg.norm(a)
    u = np.cross(f, a)
    m3 = joint(side, "HandMiddle3")
    curl = (m3 - md) - f * (m3 - md).dot(f)
    if curl.dot(n) < 0:
        n = -n
    out[side] = tuple(round(float(x), 3) for x in (n.dot(f), n.dot(a), n.dot(u)))
    print("AVUÇ NORMALİ %s: %d köşe, (f, a, u) = %s" % (side, len(pts), out[side]))
print("PALM_NF[...] =", out)
