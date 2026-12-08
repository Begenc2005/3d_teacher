"""Unity ModelImporter humanDescription'ını (human + skeleton) Blender iskeletinden hesaplar.

Unity bir FBX'i ilk kez içe aktarırken .meta'da Humanoid eşlemesi yoksa otomatik eşleme dener; mixamorig:Root
yüzünden bacakları bulamayıp "Required human bone LeftUpperLeg not found" hatası verir. Bu modül, Unity'nin
kendi ürettiği değerlerle (TeacherMale_LOD0.fbx.meta) birebir aynı human/skeleton listesini üretir; böylece
.meta ilk içe aktarmada doğru eşlemeyi taşır.

Dönüşüm (c3_finalize/anim export ayarları: axis_forward=-Z, axis_up=Y, bake_space_transform, birincil kemik
ekseni Y): kemik yerel matrisi L = ebeveyn.matrix_local^-1 · kemik.matrix_local (Blender armatür uzayı);
Unity konumu (-x, y, z), döndürme (x, -y, -z, w). Armatür düğümü X ekseninde -90°.

blender -b <dosya.blend> -P unity_skeleton.py -- <kök_adı> <çıktı.json> [ek_nesne ...]
"""
import json
import sys

import bpy
from mathutils import Matrix

P = "mixamorig:"


def human_map():
    m = {"Hips": "Hips", "Spine": "Spine", "Chest": "Spine1", "UpperChest": "Spine2", "Neck": "Neck",
         "Head": "Head", "Jaw": "Jaw", "LeftEye": "LeftEye", "RightEye": "RightEye"}
    for side in ("Left", "Right"):
        m[side + "Shoulder"] = side + "Shoulder"
        m[side + "UpperArm"] = side + "Arm"
        m[side + "LowerArm"] = side + "ForeArm"
        m[side + "Hand"] = side + "Hand"
        m[side + "UpperLeg"] = side + "UpLeg"
        m[side + "LowerLeg"] = side + "Leg"
        m[side + "Foot"] = side + "Foot"
        m[side + "Toes"] = side + "ToeBase"
        for human, mix in (("Thumb", "Thumb"), ("Index", "Index"), ("Middle", "Middle"), ("Ring", "Ring"),
                           ("Little", "Pinky")):
            for i, part in enumerate(("Proximal", "Intermediate", "Distal")):
                m["%s %s %s" % (side, human, part)] = "%sHand%s%d" % (side, mix, i + 1)
    return m


# Unity'nin yazdığı sıra (TeacherMale_LOD0.fbx.meta ile aynı)
HUMAN_ORDER = ["Hips", "LeftUpperLeg", "RightUpperLeg", "LeftLowerLeg", "RightLowerLeg", "LeftFoot", "RightFoot",
               "Spine", "Chest", "UpperChest", "Neck", "Head", "LeftShoulder", "RightShoulder", "LeftUpperArm",
               "RightUpperArm", "LeftLowerArm", "RightLowerArm", "LeftHand", "RightHand", "LeftToes", "RightToes",
               "LeftEye", "RightEye", "Jaw"]
for _side in ("Left", "Right"):
    for _f in ("Thumb", "Index", "Middle", "Ring", "Little"):
        for _p in ("Proximal", "Intermediate", "Distal"):
            HUMAN_ORDER.append("%s %s %s" % (_side, _f, _p))


def _r(v):
    return [float("%.9g" % x) for x in v]


def compute(rig, root_name, extra_objects=()):
    hm = human_map()
    names = {b.name for b in rig.data.bones}
    human = [(h, P + hm[h]) for h in HUMAN_ORDER if P + hm[h] in names]
    skel = [dict(name=root_name, position=[0, 0, 0], rotation=[0, 0, 0, 1], scale=[1, 1, 1]),
            dict(name=rig.name, position=[0, 0, 0], rotation=[-0.70710677, 0, 0, 0.70710677], scale=[1, 1, 1])]

    def walk(b):
        parent = b.parent.matrix_local if b.parent else Matrix.Identity(4)
        L = parent.inverted() @ b.matrix_local
        t = L.to_translation()
        q = L.to_quaternion()
        skel.append(dict(name=b.name, position=_r((-t.x, t.y, t.z)), rotation=_r((q.x, -q.y, -q.z, q.w)),
                         scale=[1, 1, 1]))
        for c in sorted(b.children, key=lambda x: x.name.lower()):   # Unity: sortHierarchyByName (büyük/küçük harf duyarsız)
            walk(c)

    for b in sorted((b for b in rig.data.bones if b.parent is None), key=lambda x: x.name.lower()):
        walk(b)
    for o in sorted(extra_objects, key=str.lower):
        skel.append(dict(name=o, position=[0, 0, 0], rotation=[0, 0, 0, 1], scale=[1, 1, 1]))
    return dict(human=[dict(humanName=h, boneName=b) for h, b in human], skeleton=skel)


if __name__ == "__main__":
    argv = sys.argv[sys.argv.index("--") + 1:]
    data = compute(bpy.data.objects["Armature"], argv[0], argv[2:])
    with open(argv[1], "w") as f:
        json.dump(data, f, indent=1)
    print("UNITY_SKELETON", len(data["human"]), "insan kemiği", len(data["skeleton"]), "düğüm ->", argv[1])
