"""Faz 4b — kol yardımcı (twist) kemikleri: ceket omzu ve kol ağzı doğrusal deri bağlamada bozulmasın.

Her kol için iki yaprak kemik (61 -> 65 kemik, kılavuz sınırı 70):
  mixamorig:<Side>ArmTwist      Shoulder'ın çocuğu, üst kolla aynı dinlenme ekseni; üst kol dönüşünün yarısını
                                alır (UPPER). Omuz başı köşeleri (Shoulder/Spine2 ile Arm arasında karışık) ağırlığını
                                bu kemiğe devreder: iki kemik arasında doğrusal karışım (kiriş -> omuz çöker/kabarır)
                                yerine yarım açılı yay; omuz üstündeki ped köşeleri (eklemin üstü) ayrıca köprücüğe
                                doğru kaydırılır (PAD), kol kalkınca ceket omzu düz kalır.
  mixamorig:<Side>ForeArmTwist  ForeArm'ın çocuğu, ön kolun ortasında; elin ön kol eksenindeki bükümünün yarısını
                                alır (LOWER). Ön kol köşeleri dirsekten bileğe doğru bu kemiğe geçer: bilek bükümü
                                ön kola yayılır (kol ağzı/manşet şeker kâğıdı gibi bükülmez).

Animator bu kemiklere dokunmaz (Humanoid eşlemesi dışında); Unity'de ArmHelperBones.cs, Blender'da burada eklenen
kısıt/sürücüler aynı kuralı uygular (önizleme ve çakışma denetimi Unity ile aynı deformasyonu görür).
"""
import json
import math

import bpy
from mathutils import Vector

P = "mixamorig:"
SIDES = ("Left", "Right")
UPPER = 0.5     # üst kol yardımcısı: kol dönüşünün oranı (Unity: ArmHelperBones.upperArmShare)
LOWER = 0.5     # ön kol yardımcısı: el bükümünün oranı (Unity: ArmHelperBones.foreArmShare)
PAD = 0.75      # eklemin 5 cm üstündeki köşelerde kola bağlılığın bu kadarı köprücüğe döner
FA_RAMP = (0.15, 0.85)   # ön kol boyunca (dirsek 0 -> bilek 1) yardımcı kemiğe geçiş


def names(side):
    return P + side + "ArmTwist", P + side + "ForeArmTwist"


def helper_names():
    return [n for s in SIDES for n in names(s)]


def _smooth(a, b, x):
    t = min(1.0, max(0.0, (x - a) / (b - a)))
    return t * t * (3 - 2 * t)


def add_bones(rig):
    """Kemikleri ekler (dinlenme pozunda); A-poz kaydı (apose_rest) varsa yardımcıları da ekler."""
    view = bpy.context.view_layer
    for o in view.objects:
        o.select_set(False)
    view.objects.active = rig
    rig.select_set(True)
    bpy.ops.object.mode_set(mode='EDIT')
    eb = rig.data.edit_bones
    for side in SIDES:
        up, low = names(side)
        arm, fa = eb[P + side + "Arm"], eb[P + side + "ForeArm"]
        for n in (up, low):
            if n in eb:
                eb.remove(eb[n])
        u = eb.new(up)
        u.head, u.tail, u.roll = arm.head.copy(), arm.tail.copy(), arm.roll
        u.parent = eb[P + side + "Shoulder"]
        u.use_connect = False
        u.use_deform = True
        lo = eb.new(low)
        lo.head, lo.tail, lo.roll = (fa.head + fa.tail) * 0.5, fa.tail.copy(), fa.roll
        lo.parent = fa
        lo.use_connect = False
        lo.use_deform = True
    bpy.ops.object.mode_set(mode='OBJECT')
    if "apose_rest" in rig.data:
        data = json.loads(rig.data["apose_rest"])
        for side in SIDES:
            up, low = names(side)
            ah, at, ar = data[P + side + "Arm"]
            fh, ft, fr = data[P + side + "ForeArm"]
            data[up] = [ah, at, ar]
            data[low] = [[(a + b) * 0.5 for a, b in zip(fh, ft)], ft, fr]
        rig.data["apose_rest"] = json.dumps(data)
    drive(rig)


def drive(rig):
    """Blender tarafı: üst kol yardımcısı = Arm'ın yerel dönüşünün UPPER'ı (kısıt), ön kol yardımcısı = elin
    yerel Y bükümünün LOWER'ı (sürücü; basit ifade, Python izni gerekmez)."""
    for side in SIDES:
        up, low = names(side)
        pb = rig.pose.bones[up]
        for c in list(pb.constraints):
            pb.constraints.remove(c)
        c = pb.constraints.new('COPY_ROTATION')
        c.name = "yarim_kol"
        c.target = rig
        c.subtarget = P + side + "Arm"
        c.owner_space = c.target_space = 'LOCAL'
        c.mix_mode = 'REPLACE'
        c.influence = UPPER
        pl = rig.pose.bones[low]
        pl.rotation_mode = 'QUATERNION'
        for i in range(4):
            pl.driver_remove("rotation_quaternion", i)
        for i, expr in ((0, "cos(tw*%.4f)" % (LOWER * 0.5)), (2, "sin(tw*%.4f)" % (LOWER * 0.5))):
            d = pl.driver_add("rotation_quaternion", i).driver
            d.type = 'SCRIPTED'
            v = d.variables.new()
            v.name = "tw"
            v.type = 'TRANSFORMS'
            t = v.targets[0]
            t.id = rig
            t.bone_target = P + side + "Hand"
            t.transform_type = 'ROT_Y'
            t.rotation_mode = 'SWING_TWIST_Y'
            t.transform_space = 'LOCAL_SPACE'
            d.expression = expr


def reweight(rig, obj, lower=True, pad=None):
    """Omuz ve ön kol ağırlıklarını yardımcı kemiklere devreder (dinlenme pozunda konum değişmez).
    lower=False: yalnız omuz başı (Faz 6, B2'de kol indirilirken); pad: PAD yerine (None = PAD)."""
    pad = PAD if pad is None else pad
    groups = {g.name: g for g in obj.vertex_groups}
    mw = obj.matrix_world
    rmw = rig.matrix_world
    moved = 0
    for side in SIDES:
        up, low = names(side)
        sh, sp, arm = P + side + "Shoulder", P + "Spine2", P + side + "Arm"
        fa = P + side + "ForeArm"
        if arm not in groups and fa not in groups:
            continue
        g_up = groups.get(up) or obj.vertex_groups.new(name=up)
        g_low = groups.get(low) or obj.vertex_groups.new(name=low)
        groups[up], groups[low] = g_up, g_low
        A = rmw @ rig.data.bones[arm].head_local
        E = rmw @ rig.data.bones[fa].head_local
        Wr = rmw @ rig.data.bones[P + side + "Hand"].head_local
        ew = Wr - E
        idx = {n: groups[n].index for n in (sh, sp, arm, fa) if n in groups}
        for v in obj.data.vertices:
            w = {g.group: g.weight for g in v.groups}
            p = mw @ v.co
            a = w.get(idx.get(arm, -1), 0.0)
            s_sh = w.get(idx.get(sh, -1), 0.0)
            s_sp = w.get(idx.get(sp, -1), 0.0)
            s = s_sh + s_sp
            if a > 0.005 and s > 0.005 and (p - A).length < 0.2:
                T = a + s
                t = a / T * (1.0 - pad * _smooth(0.0, 0.05, p.z - A.z))
                if t <= 0.5:
                    rest, h, a2 = T * (1 - 2 * t), T * 2 * t, 0.0
                else:
                    rest, h, a2 = 0.0, T * 2 * (1 - t), T * (2 * t - 1)
                for n, val in ((sh, rest * s_sh / s), (sp, rest * s_sp / s), (arm, a2)):
                    if val > 1e-4:
                        groups[n].add([v.index], val, 'REPLACE')
                    else:
                        groups[n].remove([v.index])
                g_up.add([v.index], h, 'ADD')
                moved += 1
            f = w.get(idx.get(fa, -1), 0.0) if lower else 0.0
            if f > 0.005:
                u = (p - E).dot(ew) / ew.length_squared
                g = _smooth(FA_RAMP[0], FA_RAMP[1], u)
                if g > 1e-3:
                    if f * (1 - g) > 1e-4:
                        groups[fa].add([v.index], f * (1 - g), 'REPLACE')
                    else:
                        groups[fa].remove([v.index])
                    g_low.add([v.index], f * g, 'ADD')
                    moved += 1
    return moved


CUFF_HAND = 0.6           # kol ağzında bileğe en çok bu kadar el payı
CUFF_RAMP = (0.86, 1.02)  # ön kol boyunca (dirsek 0 -> bilek 1) el payının arttığı bölge


def cuff_smooth(rig, obj):
    """Kıyafet kol ağızlarında (ceket kolu, gömlek manşeti, elbise kol ağzı) el payı halka boyunca aynı ve yumuşak:
    yalnız ön kol eksenindeki konuma bağlı. Aktarılan ağırlıklar köşeden köşeye değişiyordu; bilek bükülünce kol
    ağzı üçgen çentikle çekiliyor, gömlek manşeti ceket kolundan taşıyordu (birleşik ellerde yırtık gibi). Payın
    tamamen kaldırılması da bükülen bilek derisini kol ağzından taşırıyordu."""
    groups = {g.name: g for g in obj.vertex_groups}
    mw = obj.matrix_world
    rmw = rig.matrix_world
    moved = 0
    for side in SIDES:
        fa, tw, hd = P + side + "ForeArm", names(side)[1], P + side + "Hand"
        if hd not in groups or fa not in groups:
            continue
        g_tw = groups.get(tw) or obj.vertex_groups.new(name=tw)
        groups[tw] = g_tw
        idx = {groups[n].index: n for n in (fa, tw, hd)}
        E = rmw @ rig.data.bones[fa].head_local
        Wr = rmw @ rig.data.bones[hd].head_local
        ew = Wr - E
        for v in obj.data.vertices:
            w = {idx[g.group]: g.weight for g in v.groups if g.group in idx}
            T = sum(w.values())
            if T < 1e-4:
                continue
            u = (mw @ v.co - E).dot(ew) / ew.length_squared
            if u < CUFF_RAMP[0] - 0.05:
                continue
            h = CUFF_HAND * _smooth(CUFF_RAMP[0], CUFF_RAMP[1], u)
            rest = T * (1.0 - h)
            a, b = w.get(fa, 0.0), w.get(tw, 0.0)
            if a + b < 1e-6:
                a, b = 0.0, 1.0
            vals = {fa: rest * a / (a + b), tw: rest * b / (a + b), hd: T * h}
            for n, val in vals.items():
                if val > 1e-4:
                    groups[n].add([v.index], val, 'REPLACE')
                else:
                    groups[n].remove([v.index])
            moved += 1
    return moved


def apply(rig, meshes):
    add_bones(rig)
    for o in meshes:
        if o.vertex_groups:
            n = reweight(rig, o)
            if n:
                print("KOL YARDIMCI %s: %d köşe ağırlığı" % (o.name, n))
            if o.name.split(".")[0].startswith("Outfit"):
                print("MANŞET %s: %d köşe" % (o.name, cuff_smooth(rig, o)))
